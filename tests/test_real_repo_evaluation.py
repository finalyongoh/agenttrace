from __future__ import annotations

import hashlib
import json
import subprocess

import pytest

from agenttrace.evaluation.real_repo_map import (
    evaluate_real,
    load_snapshot,
    rank_metrics,
    summarize_queries,
)


def test_top1_is_hit_not_fraction_of_multiple_positive_labels():
    result = rank_metrics(["a", "noise", "b"], {"a": 3, "b": 2})
    assert result["hit_at_1"] == 1.0
    assert result["recall_at_3"] == 1.0
    assert result["mrr"] == 1.0
    assert result["ndcg_at_10"] < 1.0


def test_missing_gold_counts_as_miss_even_if_not_in_candidate_list():
    result = rank_metrics(["noise"], {"a": 3})
    assert result["hit_at_1"] == 0.0
    assert result["recall_at_10"] == 0.0
    assert result["mrr"] == 0.0
    assert result["ndcg_at_10"] == 0.0


def test_repository_macro_averaging_does_not_overweight_query_rich_repositories():
    rows = [
        {"repository": "a", "metrics": {"hit_at_1": 1.0}},
        {"repository": "a", "metrics": {"hit_at_1": 1.0}},
        {"repository": "b", "metrics": {"hit_at_1": 0.0}},
    ]
    assert summarize_queries(rows)["repository_macro"]["hit_at_1"] == 0.5


def test_snapshot_reads_pinned_git_objects_not_dirty_worktree(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    (tmp_path / "main.py").write_text("def main():\n    return 1\n")
    (tmp_path / "README.md").write_text("# Example")
    (tmp_path / ".env").write_text("do not read this file")
    git("add", ".")
    git(
        "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "snapshot"
    )
    commit = git("rev-parse", "HEAD")
    (tmp_path / "main.py").write_text("uncommitted replacement")
    snapshot = load_snapshot(tmp_path, commit)
    assert snapshot["sources"]["main.py"] == "def main():\n    return 1\n"
    assert ".env" not in snapshot["sources"]
    assert snapshot["excluded"]["policy"] == 1
    assert len(snapshot["inventory_sha256"]) == 64
    with pytest.raises(ValueError):
        load_snapshot(tmp_path, "HEAD")
    with pytest.raises(ValueError, match="not a commit"):
        load_snapshot(tmp_path, git("rev-parse", "HEAD^{tree}"))


@pytest.fixture
def pinned_local_dataset(tmp_path):
    cache = tmp_path / "cache"
    directory = cache / "tiny"
    directory.mkdir(parents=True)
    content = "def main():\n    print('run')\n"
    (directory / "main.py").write_text(content)
    for args in [
        ["init", "-q"],
        ["add", "."],
        [
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "snapshot",
        ],
    ]:
        subprocess.run(["git", *args], cwd=directory, check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=directory, text=True).strip()
    dataset = {
        "version": "test",
        "label_policy": "test",
        "annotation_review": "test",
        "repositories": [
            {
                "id": "tiny",
                "repository": "test/tiny",
                "tag": "test",
                "commit": commit,
                "split": "dev",
                "queries": [
                    {
                        "area": "execution-flow",
                        "description": "entrypoint",
                        "judgments": [
                            {
                                "path": "main.py",
                                "anchor": "def main():",
                                "grade": 3,
                                "file_sha256": hashlib.sha256(content.encode()).hexdigest(),
                                "line": 1,
                            }
                        ],
                    }
                ],
            }
        ],
    }
    path = tmp_path / "gold.json"
    return path, cache, dataset


def test_development_evaluation_never_loads_holdout_repository(pinned_local_dataset):
    path, cache, dataset = pinned_local_dataset
    heldout = json.loads(json.dumps(dataset["repositories"][0]))
    heldout.update(id="never-prepared", split="holdout")
    dataset["repositories"].append(heldout)
    path.write_text(json.dumps(dataset))
    report = evaluate_real(path, cache, split="dev")
    assert report["summary"]["queries"] == 1
    assert report["splits"]["holdout"]["queries"] == 0
    assert set(report["inventories"]) == {"tiny"}
    assert report["summary"]["query_macro"]["hit_at_1"] == 1.0


def test_gold_hash_mismatch_fails_instead_of_silently_skipping_query(pinned_local_dataset):
    path, cache, dataset = pinned_local_dataset
    dataset["repositories"][0]["queries"][0]["judgments"][0]["file_sha256"] = "f" * 64
    path.write_text(json.dumps(dataset))
    with pytest.raises(ValueError, match="gold source hash mismatch"):
        evaluate_real(path, cache, split="dev")
