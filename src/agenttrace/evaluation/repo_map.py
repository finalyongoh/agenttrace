"""Evaluate the existing repo-map pipeline against hand-authored structural gold."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path, PurePosixPath
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from tree_sitter import Query

from agenttrace.agents.analysis.nodes.area_explorer import _select_key_files
from agenttrace.agents.analysis.nodes.build_repo_map import build_repo_map_node
from agenttrace.agents.analysis.repo_map import AREA_SEEDS
from agenttrace.agents.analysis.state import AnalysisState
from agenttrace.agents.analysis.symbol_extractor import LANGUAGE_MAP, _load_query


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    content: str


class RankingTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    area: str
    relevant_files: list[str] = Field(min_length=1)


class GoldCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    rationale: str
    stratum: str
    sources: list[Source] = Field(min_length=1)
    definitions: list[str]
    edges: list[tuple[str, str]]
    ranking_targets: list[RankingTarget] = Field(default_factory=list)
    required_context_files: list[str] = Field(default_factory=list)
    critical_config_paths: list[str] = Field(default_factory=list)
    max_files: int = Field(default=15, ge=4)
    max_chars: int = Field(default=60000, gt=0)

    @model_validator(mode="after")
    def validate_gold(self) -> Self:
        paths = {source.path for source in self.sources}
        if len(paths) != len(self.sources):
            raise ValueError("duplicate source paths")
        for path in paths:
            parsed = PurePosixPath(path)
            if (
                not path
                or parsed.is_absolute()
                or ".." in parsed.parts
                or str(parsed) != path
                or "\\" in path
                or "::" in path
            ):
                raise ValueError(f"unsafe or noncanonical source path: {path}")
        for key in self.definitions:
            path, sep, symbol = key.rpartition("::")
            if not sep or not symbol or path not in paths:
                raise ValueError(f"invalid gold definition: {key}")
        for source, target in self.edges:
            if source not in paths or target not in paths or source == target:
                raise ValueError("gold edges must connect two distinct source files")
        targets = self.required_context_files + self.critical_config_paths
        for query in self.ranking_targets:
            if query.area not in AREA_SEEDS:
                raise ValueError(f"unknown analysis area: {query.area}")
            targets += query.relevant_files
        if not set(targets) <= paths:
            raise ValueError("gold target is missing from sources")
        if len(self.definitions) != len(set(self.definitions)) or len(self.edges) != len(
            set(self.edges)
        ):
            raise ValueError("duplicate gold definitions or edges")
        return self


class GoldSuite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str
    cases: list[GoldCase] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError("duplicate case ids")
        return self


def set_metrics(actual: set, expected: set) -> dict[str, Any]:
    tp, fp, fn = len(actual & expected), len(actual - expected), len(expected - actual)
    return _counts_metrics(tp, fp, fn)


def _counts_metrics(tp: int, fp: int, fn: int) -> dict[str, Any]:
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def retrieval_metrics(ranked: list[str], relevant: set[str]) -> dict[str, float | None]:
    ranked = list(dict.fromkeys(ranked))
    return {
        "recall_at_1": len(set(ranked[:1]) & relevant) / len(relevant) if relevant else None,
        "recall_at_3": len(set(ranked[:3]) & relevant) / len(relevant) if relevant else None,
        "mrr": (
            next((1 / i for i, path in enumerate(ranked, 1) if path in relevant), 0.0)
            if relevant
            else None
        ),
    }


def evaluate_case(case: GoldCase) -> dict[str, Any]:
    # The real node hydrates files from disk, as it does in the managed pipeline.
    with tempfile.TemporaryDirectory(prefix="repo-map-eval-") as directory:
        root = Path(directory)
        for source in case.sources:
            target = root / source.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source.content, encoding="utf-8")
        state: AnalysisState = {
            "run_id": f"gold-{case.id}",
            "local_repo_dir": directory,
            "source_files": [{"path": source.path} for source in case.sources],
            "critical_config_paths": case.critical_config_paths,
        }
        result = build_repo_map_node(state)
        repo_map = result.get("repo_map")
        if repo_map is None:
            raise RuntimeError("build_repo_map_node did not return a repo map")
        actual_defs = {
            f"{path}::{symbol}"
            for path, data in repo_map["files"].items()
            for symbol in data["definitions"]
        }
        actual_edges = {
            (source, target)
            for source, targets in repo_map["edges"].items()
            for target in targets
            if source != target
        }
        state.update(result)
        selected = _select_key_files(state, max_files=case.max_files, max_chars=case.max_chars)

    expected_defs, expected_edges = set(case.definitions), set(case.edges)
    selected_paths = [path for path, _ in selected]
    required = set(case.required_context_files)
    rendered_paths = set(result.get("repo_map_render", "").splitlines()) & {
        source.path for source in case.sources
    }
    rankings = []
    for query in case.ranking_targets:
        scores = repo_map["area_file_ranks"][query.area]
        # Explicit path tie-break for reproducible reporting; record ties in full scores.
        ranked = sorted(scores, key=lambda path: (-scores[path], path))
        rankings.append(
            {
                "area": query.area,
                "relevant_files": query.relevant_files,
                "ranked_files": ranked,
                "scores": {path: scores[path] for path in ranked},
                **retrieval_metrics(ranked, set(query.relevant_files)),
            }
        )
    return {
        "id": case.id,
        "stratum": case.stratum,
        "rationale": case.rationale,
        "definitions": {
            **set_metrics(actual_defs, expected_defs),
            "missing": sorted(expected_defs - actual_defs),
            "unexpected": sorted(actual_defs - expected_defs),
        },
        "edges": {
            **set_metrics(actual_edges, expected_edges),
            "missing": sorted(expected_edges - actual_edges),
            "unexpected": sorted(actual_edges - expected_edges),
        },
        "rankings": rankings,
        "context": {
            "selected_files": selected_paths,
            "required_files": sorted(required),
            "missing_files": sorted(required - set(selected_paths)),
            "recall": len(required & set(selected_paths)) / len(required) if required else None,
            "render_missing_files": sorted(required - rendered_paths),
            "render_recall": len(required & rendered_paths) / len(required) if required else None,
            "selected_chars": sum(len(content) for _, content in selected),
            "max_chars": case.max_chars,
            "max_files": case.max_files,
        },
        "symbol_tags_in_state": len(result.get("symbol_tags", [])),
        "parser_modes": {
            source.path: "tree-sitter" if Path(source.path).suffix in LANGUAGE_MAP else "regex"
            for source in case.sources
        },
    }


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    def mean(values: list[float | None]) -> float | None:
        observed = [value for value in values if value is not None]
        return sum(observed) / len(observed) if observed else None

    return {
        "cases": len(results),
        **{
            name: _counts_metrics(
                *(sum(row[name][count] for row in results) for count in ("tp", "fp", "fn"))
            )
            for name in ("definitions", "edges")
        },
        "ranking_queries": sum(len(row["rankings"]) for row in results),
        "ranking_macro": {
            metric: mean([query[metric] for row in results for query in row["rankings"]])
            for metric in ("recall_at_1", "recall_at_3", "mrr")
        },
        "context_recall_macro": mean([row["context"]["recall"] for row in results]),
        "render_recall_macro": mean([row["context"]["render_recall"] for row in results]),
    }


def run_suite(dataset: Path) -> dict[str, Any]:
    raw = dataset.read_bytes()
    suite = GoldSuite.model_validate_json(raw)
    results = [evaluate_case(case) for case in suite.cases]
    repo_root = Path(__file__).resolve().parents[3]
    tracked_paths = [
        "src/agenttrace/agents/analysis/repo_map.py",
        "src/agenttrace/agents/analysis/symbol_extractor.py",
        "src/agenttrace/agents/analysis/import_bindings.py",
        "src/agenttrace/agents/analysis/area_ranking.py",
        "src/agenttrace/agents/analysis/repo_map_renderer.py",
        "src/agenttrace/agents/analysis/nodes/build_repo_map.py",
        "src/agenttrace/agents/analysis/nodes/area_explorer.py",
        "src/agenttrace/evaluation/repo_map.py",
    ]
    tracked_paths += [
        str(path.relative_to(repo_root))
        for path in sorted((repo_root / "src/agenttrace/agents/analysis/queries").glob("*.scm"))
    ]
    query_diagnostics = {}
    for ext, language in LANGUAGE_MAP.items():
        try:
            Query(language, _load_query(ext))
            query_diagnostics[ext] = {"compiles": True, "error_type": None}
        except Exception as exc:
            # The binding's error text can change on repeat compilation; retain
            # the stable outcome and exception class rather than unstable locations.
            query_diagnostics[ext] = {"compiles": False, "error_type": type(exc).__name__}
    return {
        "dataset_version": suite.version,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "python_version": platform.python_version(),
        "python_hash_seed": os.environ.get("PYTHONHASHSEED", "random"),
        "query_diagnostics": query_diagnostics,
        "base_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo_root, text=True
        ).strip(),
        "implementation_sha256": {
            path: hashlib.sha256((repo_root / path).read_bytes()).hexdigest()
            for path in tracked_paths
        },
        "packages": {
            name: version(name)
            for name in (
                "tree-sitter",
                "tree-sitter-python",
                "tree-sitter-typescript",
                "tree-sitter-javascript",
                "tree-sitter-go",
                "tree-sitter-java",
                "tree-sitter-rust",
            )
        },
        "summary": summarize(results),
        "cohorts": {
            "default_native_dispatch": summarize(
                [row for row in results if not row["stratum"].endswith(("fallback", "budget"))]
            ),
            "fallback_probes": summarize(
                [row for row in results if row["stratum"].endswith("fallback")]
            ),
            "budget_stress": summarize(
                [row for row in results if row["stratum"].endswith("budget")]
            ),
        },
        "strata": {
            stratum: summarize([row for row in results if row["stratum"] == stratum])
            for stratum in sorted({row["stratum"] for row in results})
        },
        "results": results,
    }


def markdown_report(report: dict[str, Any]) -> str:
    def pct(value: float | None) -> str:
        return "N/A" if value is None else f"{100 * value:.1f}%"

    lines = [
        "# Repo-map structural baseline",
        "",
        f"Dataset: `{report['dataset_version']}`; base commit: `{report['base_commit']}`.",
        "",
        "Diagnostic synthetic cases, not a representative real-repository accuracy estimate.",
        "Evaluation invokes no LLM, network or database. Implementation hashes identify the code under test.",
        "No pass threshold is imposed.",
        "Edges mean file dependencies (imports and resolved symbol use); self-edges are excluded.",
        "Parser modes report configured dispatch; internal exception fallback is not instrumented.",
        "Rank ties use path order; full scores, omissions and provenance are in the companion JSON.",
        "The default_native_dispatch cohort means configured support, not guaranteed parser success.",
        "",
        "| Case | Definitions P/R | Edges P/R | Area R@1 / R@3 | Context recall | Render recall |",
        "|---|---|---|---|---|---|",
    ]
    for row in report["results"]:
        ranking = (
            "; ".join(
                f"{pct(query['recall_at_1'])} / {pct(query['recall_at_3'])}"
                for query in row["rankings"]
            )
            or "N/A"
        )
        lines.append(
            f"| {row['id']} | {pct(row['definitions']['precision'])} / "
            f"{pct(row['definitions']['recall'])} | {pct(row['edges']['precision'])} / "
            f"{pct(row['edges']['recall'])} | {ranking} | "
            f"{pct(row['context']['recall'])} | {pct(row['context']['render_recall'])} |"
        )
    lines += ["", "## Aggregate (micro structure, macro query/context)", "", "```json"]
    lines += [json.dumps(report["summary"], indent=2), "```", "", "## Cohorts", ""]
    lines += [
        "| Cohort | Cases | Definitions recall | Edges P/R | Context recall |",
        "|---|---|---|---|---|",
    ]
    for name, cohort in report["cohorts"].items():
        lines.append(
            f"| {name} | {cohort['cases']} | {pct(cohort['definitions']['recall'])} | "
            f"{pct(cohort['edges']['precision'])} / {pct(cohort['edges']['recall'])} | "
            f"{pct(cohort['context_recall_macro'])} |"
        )
    lines += [
        "",
        "## Parser diagnostics",
        "",
        "Compilation probes use the installed grammar and current production query files.",
        "A failed query triggers regex fallback in the current extractor; passing snippet scores",
        "do not establish that Tree-sitter extraction worked.",
        "",
        "| Extension | Query compiles | Error type |",
        "|---|---|---|",
    ]
    for ext, diagnostic in report["query_diagnostics"].items():
        lines.append(f"| {ext} | {diagnostic['compiles']} | {diagnostic['error_type'] or '—'} |")
    empty_tags = sum(row["symbol_tags_in_state"] == 0 for row in report["results"])
    lines += [
        "",
        f"Node output has empty symbol_tags in {empty_tags}/{len(report['results'])} cases.",
        "Configured dispatch is recorded per source; exception fallback is not instrumented per file.",
        "",
        "## Mismatches",
        "",
    ]
    for row in report["results"]:
        messages = []
        for name in ("definitions", "edges"):
            for key in ("missing", "unexpected"):
                if row[name][key]:
                    messages.append(f"{name} {key}: {row[name][key]}")
        for key in ("missing_files", "render_missing_files"):
            if row["context"][key]:
                messages.append(f"context {key}: {row['context'][key]}")
        if messages:
            lines += [f"### {row['id']}", "", row["rationale"], ""]
            lines += [f"- {message}" for message in messages]
            lines.append("")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run_suite(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    args.output.with_suffix(".md").write_text(markdown_report(report), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
