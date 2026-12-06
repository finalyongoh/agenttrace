import pytest

from agenttrace.agents.analysis.area_ranking import blend_area_scores
from agenttrace.agents.analysis.repo_map import AREA_SEEDS, build_repo_map


@pytest.mark.parametrize(
    ("support", "weight"),
    [
        ("pkg/client_test.go", 0.25),
        ("pkg/test_helpers/client.rs", 0.75),
        ("pkg/test_utils.py", 0.75),
        ("pkg/testclient.py", 0.75),
    ],
)
def test_runtime_prior_applies_to_structural_hubs_as_well_as_role_relevance(support, weight):
    files = {
        "pkg/client.py": {"definitions": ["request", "send"]},
        support: {"definitions": ["request", "send"]},
    }
    scores = blend_area_scores(
        files,
        {"pkg/client.py": 0.01, support: 0.99},
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=weight,
    )
    assert scores["pkg/client.py"] > scores[support]


def test_testing_support_is_still_retrievable_in_examples_area():
    files = {"pkg/testing.py": {"definitions": ["TestClient"]}, "pkg/client.py": {}}
    scores = blend_area_scores(
        files,
        dict.fromkeys(files, 0.5),
        "examples-and-tests",
        seeds=AREA_SEEDS["examples-and-tests"],
        weight=0.75,
    )
    assert scores["pkg/testing.py"] > scores["pkg/client.py"]


def test_role_plural_does_not_hide_application_module():
    files = {"lib/applications.py": {"definitions": ["mount"]}, "lib/helpers.py": {}}
    scores = blend_area_scores(
        files,
        dict.fromkeys(files, 0.5),
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["lib/applications.py"] > scores["lib/helpers.py"]


def test_rust_directory_module_retains_its_handler_role():
    files = {
        "pkg/src/handler/mod.rs": {"definitions": ["call"]},
        "pkg/src/helpers.rs": {"definitions": ["dispatch"]},
    }
    scores = blend_area_scores(
        files,
        dict.fromkeys(files, 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/src/handler/mod.rs"] > scores["pkg/src/helpers.rs"]


def test_support_looking_substring_does_not_demote_runtime_inspection_module():
    files = {"pkg/inspection/client.py": {}, "pkg/client.py": {}}
    structural = dict.fromkeys(files, 0.5)
    scores = blend_area_scores(
        files, structural, "execution-flow", seeds=AREA_SEEDS["execution-flow"], weight=0.75
    )
    assert scores["pkg/inspection/client.py"] == scores["pkg/client.py"]


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("pkg/journal.go", "package pkg\nfunc Commit() {}\nfunc Rollback() {}"),
        (
            "pkg/records.py",
            "class Records:\n    def get(self): pass\n    def put(self): pass\n    def delete(self): pass\n",
        ),
        (
            "pkg/reader.py",
            "class Reader:\n    def begin_array(self): pass\n    def end_array(self): pass\n",
        ),
    ],
)
def test_native_stateful_operation_pairs_establish_storage_role(path, content):
    graph = build_repo_map(
        [{"path": path, "content": content}, {"path": "pkg/helper.py", "content": ""}]
    )
    scores = blend_area_scores(
        graph["files"],
        {path: 0.2, "pkg/helper.py": 0.8},
        "state-and-storage",
        seeds=AREA_SEEDS["state-and-storage"],
        weight=0.75,
    )
    assert scores[path] > scores["pkg/helper.py"]


def test_public_bidirectional_conversion_api_is_an_execution_boundary():
    graph = build_repo_map(
        [
            {
                "path": "pkg/Codec.java",
                "content": "public class Codec { public void fromXml() {} public void toXml() {} }",
            },
            {
                "path": "pkg/Helper.java",
                "content": "public class Helper { public void normalize() {} }",
            },
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/Codec.java": 0.2, "pkg/Helper.java": 0.8},
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/Codec.java"] > scores["pkg/Helper.java"]


@pytest.mark.parametrize(
    "content",
    [
        "class Codec { private void fromXml() {} private void toXml() {} }",
        "// public void fromXml() {} public void toXml() {}\nclass Codec {}",
        "public class Codec { public void fromXml() {} public void toBinary() {} }",
    ],
)
def test_private_or_unpaired_conversion_names_do_not_displace_public_entry(content):
    graph = build_repo_map(
        [
            {"path": "pkg/Codec.java", "content": content},
            {"path": "pkg/Main.java", "content": "public class Main { public void main() {} }"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/Main.java"] > scores["pkg/Codec.java"]


@pytest.mark.parametrize("path", ["pkg/db.go", "pkg/tx.go"])
def test_database_and_transaction_abbreviations_retain_state_role(path):
    files = {path: {}, "pkg/helper.go": {}}
    scores = blend_area_scores(
        files,
        dict.fromkeys(files, 0.5),
        "state-and-storage",
        seeds=AREA_SEEDS["state-and-storage"],
        weight=0.75,
    )
    assert scores[path] > scores["pkg/helper.go"]
