import math

from agenttrace.agents.analysis.area_ranking import blend_area_scores
from agenttrace.agents.analysis.repo_map import build_repo_map


def test_execution_anchor_beats_generic_dependency_hub_without_repository_names():
    files = {
        "src/main.py": {"definitions": ["main", "dispatchRequest"], "category": "source"},
        "src/helpers.py": {"definitions": ["normalize"], "category": "source"},
    }
    scores = blend_area_scores(
        files,
        {"src/main.py": 0.1, "src/helpers.py": 0.9},
        "execution-flow",
        seeds={"main", "handler"},
        weight=0.75,
    )
    assert scores["src/main.py"] > scores["src/helpers.py"]
    assert math.isclose(sum(scores.values()), 1.0)


def test_examples_and_tests_do_not_displace_runtime_files_for_runtime_area():
    files = {
        "src/server.ts": {"definitions": ["dispatchRequest"], "category": "source"},
        "tests/server.test.ts": {"definitions": ["testDispatchRequest"], "category": "test"},
    }
    scores = blend_area_scores(
        files, dict.fromkeys(files, 0.5), "execution-flow", seeds={"server"}, weight=1.0
    )
    assert scores["src/server.ts"] > scores["tests/server.test.ts"]


def test_no_relevance_signal_preserves_original_structural_distribution():
    files = {"alpha.py": {"definitions": ["alpha"]}, "beta.py": {"definitions": ["beta"]}}
    structural = {"alpha.py": 0.2, "beta.py": 0.8}
    assert (
        blend_area_scores(files, structural, "state-and-storage", seeds={"memory"}, weight=1.0)
        == structural
    )


def test_explicit_zero_weight_is_exact_structural_baseline():
    files = {"main.py": {"definitions": ["main"]}, "util.py": {"definitions": ["util"]}}
    structural = {"main.py": 0.1, "util.py": 0.9}
    assert (
        blend_area_scores(files, structural, "execution-flow", seeds={"main"}, weight=0.0)
        == structural
    )


def test_production_area_ranking_preserves_entry_relevance_against_dependency_sink():
    result = build_repo_map(
        [
            {
                "path": "src/main.py",
                "content": "from helpers import normalize\ndef main():\n    return normalize()\n",
            },
            {"path": "src/helpers.py", "content": "def normalize():\n    return 1\n"},
        ]
    )
    scores = result["area_file_ranks"]["execution-flow"]
    assert scores["src/main.py"] > scores["src/helpers.py"]


def test_explicit_user_file_personalization_remains_authoritative():
    result = build_repo_map(
        [
            {"path": "main.py", "content": "def main():\n    print('run')\n"},
            {"path": "util.py", "content": "def normalize():\n    return 1\n"},
        ],
        mentioned_fnames=["util.py"],
    )
    scores = result["area_file_ranks"]["execution-flow"]
    assert scores["util.py"] > scores["main.py"]


def test_inspection_runtime_directory_is_not_penalized_as_a_test():
    files = {
        "src/inspection/server.py": {"definitions": ["dispatch_request"], "category": "test"},
        "src/legacy.py": {"definitions": ["run"], "category": "source"},
    }
    structural = dict.fromkeys(files, 0.5)
    scores = blend_area_scores(files, structural, "execution-flow", seeds={"server"}, weight=0.75)
    assert scores["src/inspection/server.py"] > scores["src/legacy.py"]
