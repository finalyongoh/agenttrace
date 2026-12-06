from __future__ import annotations

import pytest

from agenttrace.evaluation.repo_map import (
    GoldCase,
    GoldSuite,
    evaluate_case,
    main,
    retrieval_metrics,
    run_suite,
    set_metrics,
    summarize,
)


def test_set_metrics_count_false_edges_and_missing_edges():
    result = set_metrics({"a", "b"}, {"a", "c"})
    assert result == {"tp": 1, "fp": 1, "fn": 1, "precision": 0.5, "recall": 0.5, "f1": 0.5}


def test_empty_sets_do_not_report_perfect_accuracy():
    assert set_metrics(set(), set())["precision"] is None
    assert set_metrics(set(), {"missing"})["recall"] == 0.0


def test_summary_pools_counts_instead_of_averaging_small_and_large_cases():
    rows = [
        {
            "definitions": {"tp": tp, "fp": fp, "fn": fn},
            "edges": {"tp": 0, "fp": 0, "fn": 0},
            "rankings": [],
            "context": {"recall": context, "render_recall": context},
        }
        for tp, fp, fn, context in [(1, 0, 0, 1.0), (0, 9, 9, None)]
    ]
    result = summarize(rows)
    assert result["definitions"]["precision"] == 0.1
    assert result["definitions"]["recall"] == 0.1
    assert result["context_recall_macro"] == 1.0
    assert result["ranking_macro"]["mrr"] is None


def test_retrieval_metrics_count_missing_targets_and_deduplicate_candidates():
    result = retrieval_metrics(["noise", "good", "good"], {"good", "missing"})
    assert result == {"recall_at_1": 0.0, "recall_at_3": 0.5, "mrr": 0.5}


def test_no_candidates_is_zero_retrieval():
    assert retrieval_metrics([], {"target"}) == {
        "recall_at_1": 0.0,
        "recall_at_3": 0.0,
        "mrr": 0.0,
    }


def test_gold_rejects_escaping_paths_and_unknown_targets():
    for source_path, required_path in [("../escape.py", "../escape.py"), ("a.py", "absent.py")]:
        with pytest.raises(ValueError):
            GoldCase.model_validate(
                {
                    "id": "invalid",
                    "rationale": "invalid gold must never silently inflate scores",
                    "stratum": "python",
                    "sources": [{"path": source_path, "content": ""}],
                    "definitions": [],
                    "edges": [],
                    "required_context_files": [required_path],
                }
            )


def test_evaluation_exercises_real_map_and_reports_context_budget_omissions():
    case = GoldCase.model_validate(
        {
            "id": "standalone",
            "rationale": "A CLI definition is necessary even without inbound references.",
            "stratum": "python",
            "sources": [{"path": "cli.py", "content": "def main():\n    return 42\n"}],
            "definitions": ["cli.py::main"],
            "edges": [],
            "required_context_files": ["cli.py"],
            "max_chars": 1,
            "ranking_targets": [{"area": "execution-flow", "relevant_files": ["cli.py"]}],
        }
    )
    result = evaluate_case(case)
    assert result["definitions"]["recall"] == 1.0
    assert result["context"]["missing_files"] == ["cli.py"]
    assert result["context"]["recall"] == 0.0
    assert result["rankings"][0]["recall_at_1"] == 1.0
    assert evaluate_case(case) == result


def test_checked_in_suite_runs_offline_and_cli_writes_inspectable_evidence(tmp_path, monkeypatch):
    import json
    import sys
    from pathlib import Path

    dataset = Path(__file__).parent / "fixtures/repo_map_gold/v1.json"
    suite = GoldSuite.model_validate_json(dataset.read_bytes())
    output = tmp_path / "baseline.json"
    monkeypatch.setattr(
        sys, "argv", ["repo_map", "--dataset", str(dataset), "--output", str(output)]
    )
    main()
    report = json.loads(output.read_text())
    assert report["summary"]["cases"] == len(suite.cases)
    assert {row["id"] for row in report["results"]} == {case.id for case in suite.cases}
    assert len(report["dataset_sha256"]) == 64
    assert report["implementation_sha256"]
    assert "Mismatches" in output.with_suffix(".md").read_text()
    assert json.loads(json.dumps(run_suite(dataset))) == report
