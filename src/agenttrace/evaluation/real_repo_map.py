"""Pinned real-repository area-ranking evaluation; source code is never executed."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import tempfile
from collections import Counter
from importlib.metadata import version
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agenttrace.agents.analysis.area_ranking import DEFAULT_RELEVANCE_WEIGHT
from agenttrace.agents.analysis.nodes.area_explorer import _select_key_files
from agenttrace.agents.analysis.nodes.build_file_catalog import build_file_catalog
from agenttrace.agents.analysis.nodes.build_repo_map import build_repo_map_node
from agenttrace.agents.analysis.repo_map import AREA_SEEDS
from agenttrace.agents.analysis.state import AnalysisState

SOURCE_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".java", ".rs"}
CONFIG_EXTENSIONS = {".json", ".yml", ".yaml", ".toml"}
MAX_FILE_BYTES = 256 * 1024


class Judgment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    anchor: str = Field(min_length=1)
    grade: int = Field(ge=1, le=3)
    file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    line: int = Field(ge=1)


class QueryGold(BaseModel):
    model_config = ConfigDict(extra="forbid")
    area: str
    description: str
    judgments: list[Judgment] = Field(min_length=1)


class RepositoryGold(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    repository: str = Field(pattern=r"^[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+$")
    tag: str
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    split: Literal["dev", "holdout"]
    queries: list[QueryGold] = Field(min_length=1)


class RealGold(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str
    label_policy: str
    annotation_review: str
    repositories: list[RepositoryGold] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_queries(self):
        if len({repo.id for repo in self.repositories}) != len(self.repositories):
            raise ValueError("duplicate repository id")
        for repo in self.repositories:
            if len({q.area for q in repo.queries}) != len(repo.queries):
                raise ValueError("duplicate area query")
            for query in repo.queries:
                if query.area not in AREA_SEEDS:
                    raise ValueError(f"unknown area: {query.area}")
                if len({j.path for j in query.judgments}) != len(query.judgments):
                    raise ValueError("duplicate file judgment")
        return self


def _git(directory: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    return subprocess.check_output(
        ["git", *args],
        cwd=directory,
        input=input_bytes,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
    )


def load_snapshot(directory: Path, commit: str) -> dict[str, Any]:
    if len(commit) != 40 or any(char not in "0123456789abcdef" for char in commit):
        raise ValueError("an immutable full commit SHA is required")
    if _git(directory, "cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("pinned object is not a commit")
    entries = _git(directory, "ls-tree", "-r", "-l", "-z", commit).split(b"\0")
    wanted = []
    excluded: Counter[str] = Counter()
    for entry in entries:
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        mode, kind, blob, size = header.split()
        path = raw_path.decode("utf-8")
        parsed = PurePosixPath(path)
        if kind != b"blob" or mode not in {b"100644", b"100755"}:
            excluded["nonregular"] += 1
            continue
        if parsed.is_absolute() or ".." in parsed.parts or "\\" in path:
            raise ValueError("unsafe source path")
        if parsed.name.startswith(".env") or not (
            parsed.suffix in SOURCE_EXTENSIONS | CONFIG_EXTENSIONS
            or parsed.name == "go.mod"
            or parsed.name.startswith("Dockerfile")
            or (len(parsed.parts) == 1 and parsed.name.lower().startswith("readme"))
        ):
            excluded["policy"] += 1
            continue
        if int(size) > MAX_FILE_BYTES:
            excluded["oversize"] += 1
            continue
        wanted.append((path, blob))
    sources: dict[str, str] = {}
    digests = {}
    if wanted:
        output = _git(
            directory,
            "cat-file",
            "--batch",
            input_bytes=b"\n".join(blob for _, blob in wanted) + b"\n",
        )
        offset = 0
        for path, blob in wanted:
            end = output.index(b"\n", offset)
            actual_blob, kind, size = output[offset:end].split()
            if actual_blob != blob or kind != b"blob":
                raise ValueError("missing or mismatched pinned Git blob")
            start = end + 1
            raw = output[start : start + int(size)]
            offset = start + int(size) + 1
            try:
                sources[path] = raw.decode("utf-8")
            except UnicodeDecodeError:
                excluded["non_utf8"] += 1
                continue
            digests[path] = hashlib.sha256(raw).hexdigest()
    digest = hashlib.sha256(
        json.dumps(digests, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "sources": sources,
        "file_sha256": digests,
        "inventory_sha256": digest,
        "excluded": dict(excluded),
    }


def rank_metrics(ranked: list[str], qrels: dict[str, int]) -> dict[str, float]:
    if not qrels:
        raise ValueError("ranking queries require at least one positive judgment")
    ranked = list(dict.fromkeys(ranked))
    positives = set(qrels)
    ideal = sorted(qrels.values(), reverse=True)[:10]
    idcg = sum((2**grade - 1) / math.log2(i + 2) for i, grade in enumerate(ideal))
    dcg = sum(
        (2 ** qrels.get(path, 0) - 1) / math.log2(i + 2) for i, path in enumerate(ranked[:10])
    )
    return {
        "hit_at_1": float(bool(set(ranked[:1]) & positives)),
        "hit_at_3": float(bool(set(ranked[:3]) & positives)),
        "recall_at_3": len(set(ranked[:3]) & positives) / len(positives),
        "recall_at_10": len(set(ranked[:10]) & positives) / len(positives),
        "mrr": next((1 / i for i, path in enumerate(ranked, 1) if path in positives), 0.0),
        "ndcg_at_10": dcg / idcg,
    }


def summarize_queries(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"queries": 0, "repositories": 0, "query_macro": {}, "repository_macro": {}}
    keys = list(rows[0]["metrics"])
    repo_ids = sorted({row["repository"] for row in rows})
    per_repo = {
        repo: {
            key: sum(row["metrics"][key] for row in rows if row["repository"] == repo)
            / sum(row["repository"] == repo for row in rows)
            for key in keys
        }
        for repo in repo_ids
    }
    return {
        "queries": len(rows),
        "repositories": len(repo_ids),
        "query_macro": {key: sum(row["metrics"][key] for row in rows) / len(rows) for key in keys},
        "repository_macro": {
            key: sum(per_repo[repo][key] for repo in repo_ids) / len(repo_ids) for key in keys
        },
        "per_repository": per_repo,
    }


def _variant_scores(repo_map: dict, mode: str, weight: float) -> dict:
    if mode == "current":
        return repo_map["area_file_ranks"]
    from agenttrace.agents.analysis.repo_map import _pagerank_scores

    scores = {}
    for area, seeds in AREA_SEEDS.items():
        structural = _pagerank_scores(repo_map["files"], repo_map["edges"], seeds)
        if mode == "blend":
            from agenttrace.agents.analysis.area_ranking import blend_area_scores

            structural = blend_area_scores(
                repo_map["files"], structural, area, seeds=seeds, weight=weight
            )
        scores[area] = structural
    return scores


def evaluate_real(
    dataset: Path, cache: Path, *, split: str, mode: str = "current", weight: float = 0.0
) -> dict[str, Any]:
    raw = dataset.read_bytes()
    gold = RealGold.model_validate_json(raw)
    rows = []
    inventories = {}
    for repo in gold.repositories:
        if split != "all" and repo.split != split:
            continue
        snapshot = load_snapshot(cache / repo.id, repo.commit)
        sources = snapshot.pop("sources")
        for query in repo.queries:
            for judgment in query.judgments:
                content = sources.get(judgment.path)
                if (
                    content is None
                    or snapshot["file_sha256"].get(judgment.path) != judgment.file_sha256
                ):
                    raise ValueError(f"gold source hash mismatch: {repo.id}/{judgment.path}")
                lines = content.splitlines()
                if judgment.line > len(lines) or judgment.anchor not in lines[judgment.line - 1]:
                    raise ValueError("gold evidence anchor/line mismatch")
        with tempfile.TemporaryDirectory(prefix="real-repo-map-") as directory:
            for path, content in sources.items():
                target = Path(directory) / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            state: AnalysisState = {
                "run_id": f"real-{repo.id}",
                "local_repo_dir": directory,
                "source_files": [
                    {"path": path, "content": content} for path, content in sorted(sources.items())
                ],
                "file_tree": [{"path": path} for path in sorted(sources)],
            }
            state.update(build_file_catalog(state))
            result = build_repo_map_node(state)
            state.update(result)
            repo_map = result.get("repo_map", {})
            ranks = _variant_scores(repo_map, mode, weight)
            state["repo_map"] = {**repo_map, "area_file_ranks": ranks}
            context_files = {path for path, _ in _select_key_files(state)}
            for query in repo.queries:
                ranked = sorted(
                    ranks[query.area], key=lambda path: (-ranks[query.area][path], path)
                )
                qrels = {j.path: j.grade for j in query.judgments}
                rows.append(
                    {
                        "repository": repo.id,
                        "split": repo.split,
                        "area": query.area,
                        "metrics": rank_metrics(ranked, qrels),
                        "candidate_count": len(ranked),
                        "top_10": [
                            {"path": path, "score": ranks[query.area][path]} for path in ranked[:10]
                        ],
                        "gold_ranks": {path: ranked.index(path) + 1 for path in sorted(qrels)},
                        "context_recall": len(context_files & set(qrels)) / len(qrels),
                    }
                )
        inventories[repo.id] = {"commit": repo.commit, "candidate_count": len(sources), **snapshot}
    analysis = Path(__file__).resolve().parents[1] / "agents/analysis"
    fingerprint = {
        str(path.relative_to(analysis)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(analysis.rglob("*"))
        if path.suffix in {".py", ".scm"}
    }
    return {
        "dataset_version": gold.version,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "mode": mode,
        "weight": weight,
        "effective_relevance_weight": DEFAULT_RELEVANCE_WEIGHT if mode == "current" else weight,
        "requested_split": split,
        "python_hash_seed": os.environ.get("PYTHONHASHSEED", "random"),
        "python_version": platform.python_version(),
        "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "packages": {
            name: version(name)
            for name in (
                "tree-sitter",
                "tree-sitter-python",
                "tree-sitter-typescript",
                "tree-sitter-javascript",
                "tree-sitter-go",
            )
        },
        "implementation_sha256": fingerprint,
        "inventories": inventories,
        "summary": summarize_queries(rows),
        "splits": {
            name: summarize_queries([row for row in rows if row["split"] == name])
            for name in ("dev", "holdout")
        },
        "queries": rows,
    }


def prepare_sources(gold: RealGold, cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for repo in gold.repositories:
        target = cache / repo.id
        if not target.exists():
            target.mkdir()
            subprocess.run(["git", "init", "--bare", str(target)], check=True, capture_output=True)
        exists = subprocess.run(
            ["git", "cat-file", "-e", f"{repo.commit}^{{commit}}"], cwd=target, capture_output=True
        )
        if exists.returncode:
            subprocess.run(
                [
                    "git",
                    "-c",
                    "credential.helper=",
                    "fetch",
                    "--depth=1",
                    f"https://github.com/{repo.repository}.git",
                    repo.commit,
                ],
                cwd=target,
                check=True,
            )
        print(f"ready: {repo.id} {repo.commit}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "evaluate"])
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--split", choices=["dev", "holdout", "all"], default="dev")
    parser.add_argument("--mode", choices=["current", "pagerank", "blend"], default="current")
    parser.add_argument("--weight", type=float, default=0.0)
    args = parser.parse_args()
    if not 0 <= args.weight <= 1:
        parser.error("weight must be between zero and one")
    if args.action == "prepare":
        prepare_sources(RealGold.model_validate_json(args.dataset.read_bytes()), args.cache)
    else:
        if args.output is None:
            parser.error("evaluate requires --output")
        report = evaluate_real(
            args.dataset, args.cache, split=args.split, mode=args.mode, weight=args.weight
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
