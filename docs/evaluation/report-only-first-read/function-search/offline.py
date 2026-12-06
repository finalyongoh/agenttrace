"""Audit the archived final Markdown and replay the live tools without model calls."""

import re
import subprocess

import tiktoken
from common import HERE, SNAPSHOTS, checksum, read, write

from agenttrace.agents.analysis.react_tools import create_react_tools
from agenttrace.agents.analysis.schemas.result import COMMON_ANALYSIS_AREAS
from agenttrace.agents.analysis.source_inventory import SourceInventory
from agenttrace.agents.analysis.symbol_extractor import extract_symbols_tree_sitter


def replay(tool, case, scope, root):
    args = dict(question=case["question"], scope=scope, include_evidence=True)
    reply = tool.invoke(dict(type="tool_call", name=tool.name, id=scope, args=args))
    paths, _ = reply.artifact
    ranking = paths.splitlines()
    text = reply.content
    encoder = tiktoken.get_encoding("o200k_base")
    tokens = encoder.encode_ordinary(text)
    delivered = (
        text.splitlines() if len(tokens) <= 2048 else encoder.decode(tokens[:2048]).split("\n")[:-1]
    )
    file = None
    reached = set()
    for line in delivered:
        if line in ranking:
            file = line
        elif match := re.fullmatch(r"(\d+): (.*)", line):
            number = int(match[1])
            assert file and (root / file).read_text().splitlines()[number - 1][:160] == match[2]
            if match[2].strip() and case["next_files"].get(file) == number:
                reached.add(file)
    gold = set(case["next_files"])
    return dict(
        first=bool(ranking and ranking[0] in gold),
        any=bool(set(ranking) & gold),
        gold_files=sorted(set(ranking) & gold),
        exact_reference_line=sorted(reached),
    )


def main():
    datasets = read(HERE.parent / "rubric.json")["cases"]
    records = []
    for case in datasets:
        key = case["key"]
        root = SNAPSHOTS / key
        assert (
            subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
            == case["sha"]
        )
        assert not subprocess.check_output(["git", "-C", root, "status", "--porcelain", "-uno"])
        report = (HERE.parent / "grounded-calls" / (key + ".md")).read_text()
        matching = [
            p
            for p in SNAPSHOTS.glob(key + ".*.run.json")
            if read(p).get("report_sha256") == checksum(report)
        ]
        assert len(matching) == 1
        meta = read(matching[0])
        old = read(matching[0].with_name(matching[0].name.replace(".run.json", ".after.json")))
        assert checksum(report) == meta["report_sha256"] and meta["sections"] == 11
        areas = {area["area_id"]: area for area in old["area"]}
        assert set(areas) == {a for a, _ in COMMON_ANALYSIS_AREAS}
        refs = {r["id"]: r for r in old["refs"]}
        inventory = SourceInventory.from_directory(root, [r["path"] for r in refs.values()])
        visible = {}
        for aid, _ in COMMON_ANALYSIS_AREAS:
            ids = {i for finding in areas[aid]["findings"] for i in finding["evidence_refs"]}
            linked = [refs[i] for i in ids if i in refs]
            cited = [
                r
                for r in linked
                if r["path"] in report
                and (r.get("content_excerpt") or "").strip()
                and not inventory.validate_evidence_ref(r)
            ]
            visible[aid] = dict(
                linked=len(linked),
                linked_paths_visible=sorted({r["path"] for r in linked if r["path"] in report}),
                verified_source_and_visible_path=sorted({r["path"] for r in cited}),
            )
        files = {}
        for path in old["files"]:
            tags = extract_symbols_tree_sitter(path, (root / path).read_text())
            files[path] = {
                "definitions": [t.symbol_name for t in tags if t.tag_kind == "definition"]
            }
        tool = create_react_tools(root, {"files": files}, [])[-1]
        records.append(
            dict(
                key=key,
                commit=case["sha"],
                archived_areas=visible,
                replay={scope: replay(tool, case, scope, root) for scope in ("file", "function")},
            )
        )
    totals = {
        scope: {
            field: sum(
                len(v) if isinstance(v, list) else v
                for r in records
                for v in [r["replay"][scope][field]]
            )
            for field in records[0]["replay"][scope]
        }
        for scope in ("file", "function")
    }
    by_area = {
        aid: sum(
            bool(r["archived_areas"][aid]["verified_source_and_visible_path"]) for r in records
        )
        for aid, _ in COMMON_ANALYSIS_AREAS
    }
    write(
        HERE / "offline.json",
        dict(replay_totals=totals, archive_visible_verified=by_area, records=records),
    )
    print(totals, by_area)


if __name__ == "__main__":
    main()
