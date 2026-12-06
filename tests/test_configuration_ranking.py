import pytest

from agenttrace.agents.analysis.area_ranking import blend_area_scores, explain_area_relevance
from agenttrace.agents.analysis.repo_map import AREA_SEEDS, build_repo_map

AREA = "configuration-and-deployment"


@pytest.mark.parametrize(
    ("path", "content"),
    [
        (
            "runtime/_config.py",
            "class Options:\n    def __init__(self, value=1):\n        self.value = value\n",
        ),
        (
            "runtime/settings.ts",
            "export class Options { constructor(value: number) {} getValue() { return 1; } }",
        ),
        (
            "runtime/configuration.go",
            "package runtime\ntype Options struct {}\nfunc NewOptions() Options { return Options{} }\n",
        ),
    ],
)
def test_runtime_configuration_and_manifest_precede_incidental_ci(path, content):
    graph = build_repo_map(
        [
            {"path": path, "content": content},
            {"path": "pyproject.toml", "content": "[build-system]\nrequires=[]\n"},
            {"path": ".github/workflows/publish.yml", "content": "name: publish\n"},
            {"path": ".github/ISSUE_TEMPLATE/config.yml", "content": "name: issue\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {
            path: 0.2,
            "pyproject.toml": 0.1,
            ".github/workflows/publish.yml": 0.6,
            ".github/ISSUE_TEMPLATE/config.yml": 0.1,
        },
        AREA,
        seeds=AREA_SEEDS[AREA],
        weight=0.75,
    )
    ranked = sorted(scores, key=lambda item: (-scores[item], item))
    assert ranked[0] == path
    assert "pyproject.toml" in ranked[:3]


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("runtime/config.py", "# configuration settings loader\nOPTIONS = {}\n"),
        ("runtime/config_helpers.py", "def getEnvConfig():\n    return 1\n"),
        (
            "runtime/settings_status.py",
            "class Settings:\n    def refresh(self):\n        return 1\n",
        ),
    ],
)
def test_names_and_comments_alone_do_not_establish_runtime_configuration_role(path, content):
    graph = build_repo_map([{"path": path, "content": content}])
    details = explain_area_relevance(graph["files"], AREA, AREA_SEEDS[AREA])
    assert details[path]["role_bonus"] == 0
