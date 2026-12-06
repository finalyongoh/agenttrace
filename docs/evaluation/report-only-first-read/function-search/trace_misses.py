"""Index literal source witnesses and verify complete coverage of previously scored misses."""

import json
from pathlib import Path

from common import HERE, WORK, checksum, read, write

# Diagnostic witnesses are selected after scoring and never used by the retriever.
WITNESSES = {
    "crew": ["self.agent.plan(", "except OutputParserException as e:"],
    "aider": ["language = get_language(lang)", "query.captures(tree.root_node)", "nx.pagerank(G"],
    "dify": [
        "model_instance.invoke_llm(",
        "features.opening?.suggested_questions",
        "suggestedQuestions: config.suggested_questions",
        "!isOpeningStatement || !suggestedQuestions?.length",
        "const setAuthorization",
        "singleNodeRun(appId",
    ],
    "openhands": [
        "self.llm.completion(",
        "npm install",
        "npm run make-i18n",
        "uvicorn opendevin.server.listen:app",
        "StaticFiles(directory='./frontend/dist')",
    ],
    "browser": [
        "return self.browser_session.browser",
        "await self.browser_session.stop()",
        "if self.browser_profile.keep_alive:",
        "if not self._owns_browser_resources:",
    ],
}

# One diagnosis per failed endpoint. Topic and anchor numbers follow the fixed rubric.
REVIEWED = {
    "crew-file": {"anchor3": "source"},
    "crew-current": {"anchor3": "area_finding"},
    "aider-file": {
        "anchor1": "source",
        "anchor2": "source",
        "anchor3": "source",
        "next_file": "path_absent",
    },
    "openhands-file": {
        "topic4": "source",
        "anchor2": "reader",
        "anchor3": "dependency",
        "next_file": "reader",
    },
    "openhands-current": {"topic4": "source", "anchor1": "reader", "anchor3": "dependency"},
    "dify-current": {
        "topic4": "source",
        "anchor1": "source",
        "anchor2": "source",
        "anchor3": "source",
        "next_file": "path_absent",
    },
}
REVIEWED["aider-current"] = REVIEWED["aider-file"].copy()
REVIEWED["dify-file"] = {**REVIEWED["dify-current"], "topic5": "reader"}


def main():
    scored = read(HERE / "paired-results.json")["records"]
    questions = {c["key"]: c for c in read(HERE.parent / "rubric.json")["cases"]}
    results = {}
    for meta_file in sorted(WORK.glob("*/run.json")):
        folder = meta_file.parent
        case, arm = folder.name.rsplit("-", 1)
        archived = read(meta_file)
        captured = read(Path("tmp/report-stage-audit") / (folder.name + ".json"))
        assert (
            captured["digest"]
            == captured["expected"]
            == next(
                evt["hash"]
                for evt in read(folder / "calls.json")
                if evt["schema"] == "AreaExplorationResult"
            )
        )
        published = HERE / "reports" / case / arm
        report = (published / "report.md").read_text()
        reader = read(published / "reader.json")
        assert checksum(report) == reader["report_hash"] == archived["report_hash"]
        previews = "\n".join(captured["selected"].values())
        windows = (folder / "windows.txt").read_text()
        stages = {
            "preview": previews,
            "windows": windows,
            "area": json.dumps(archived["area_findings"], ensure_ascii=False),
            "report": report,
            "reader": json.dumps(reader["answer"], ensure_ascii=False),
        }
        misses = {}
        if case in scored:
            row = scored[case][arm]
            failed = set()
            for category, field in [("topic", "topics"), ("anchor", "anchors")]:
                for index, passed in enumerate(row[field], 1):
                    if not passed:
                        endpoint = f"{category}{index}"
                        failed.add(endpoint)
            if not row["next_file"]:
                failed.add("next_file")
            misses = REVIEWED[folder.name]
            assert failed == set(misses)
        results[folder.name] = dict(
            area_request_sha256=captured["digest"],
            report_sha256=checksum(report),
            paired=case in scored,
            misses=misses,
            approved_paths_in_report=[
                path for path in questions[case]["next_files"] if path in report
            ],
            literal_witnesses={
                marker: [name for name, text in stages.items() if marker in text]
                for marker in WITNESSES[case]
            },
        )
    write(HERE / "miss-traces.json", results)


if __name__ == "__main__":
    main()
