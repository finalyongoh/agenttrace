from unittest.mock import MagicMock

import pytest

from agenttrace.agents.analysis.nodes.area_explorer import (
    _build_mock_result,
    _sanitize_ref,
    area_explorer,
)
from agenttrace.agents.analysis.nodes.legacy.state import LegacyAnalysisState
from agenttrace.agents.analysis.schemas.result import (
    COMMON_ANALYSIS_AREAS,
    AreaExplorationResult,
    AreaFinding,
    EvidenceRef,
)


@pytest.fixture(autouse=True)
def disable_openai_api_key(monkeypatch):
    import agenttrace.config

    original_get_settings = agenttrace.config.get_settings

    def mocked_get_settings():
        settings = original_get_settings()
        from dataclasses import replace

        return replace(settings, openai_api_key=None)

    monkeypatch.setattr(agenttrace.config, "get_settings", mocked_get_settings)
    import agenttrace.agents.analysis.nodes.area_explorer as ae_module

    monkeypatch.setattr(ae_module, "get_settings", mocked_get_settings)


def test_area_explorer_returns_mock_without_api_key():
    state: LegacyAnalysisState = {
        "run_id": "test-run",
        "readme": "# Test\nA test repo.",
        "file_tree": [{"path": "src/main.py"}],
    }
    result = area_explorer(state)

    assert "area_findings" in result
    assert len(result["area_findings"]) == 8
    assert "agent_type" in result
    assert result["agent_type"] == "Unknown"
    assert "evidence_refs" in result
    assert result["evidence_refs"] == []
    assert "synthesis" in result
    assert result["synthesis"]["analysis_status"] == "completed_with_limitations"


def test_mock_result_covers_all_8_areas():
    state: LegacyAnalysisState = {"readme": "# Test"}
    result = _build_mock_result(state)

    area_ids = {af["area_id"] for af in result["area_findings"]}
    required_ids = {aid for aid, _ in COMMON_ANALYSIS_AREAS}
    assert area_ids == required_ids


def test_mock_result_uses_repo_map_and_source_files_as_evidence(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "server.ts").write_text(
        "export function createMcpServer() { return { tool: 'search' }; }\n",
        encoding="utf-8",
    )
    (repo / "package.json").write_text(
        '{"dependencies":{"@modelcontextprotocol/sdk":"latest"}}\n',
        encoding="utf-8",
    )
    state: LegacyAnalysisState = {
        "local_repo_dir": str(repo),
        "metadata": {"primary_language": "TypeScript", "topics": ["mcp", "docs"]},
        "repo_map": {
            "files": {
                "src/server.ts": {
                    "definitions": ["createMcpServer"],
                    "references": ["tool", "search"],
                    "category": "source",
                },
                "package.json": {
                    "definitions": [],
                    "references": ["@modelcontextprotocol/sdk"],
                    "category": "critical_config",
                },
            }
        },
        "file_catalog": [
            {"path": "src/server.ts", "category": "source"},
            {"path": "package.json", "category": "critical_config"},
        ],
    }

    result = _build_mock_result(state)

    assert "evidence_refs" in result
    assert result["evidence_refs"]
    assert result["evidence_refs"][0]["path"] == "src/server.ts"
    assert result["evidence_refs"][0]["source_type"] == "code"
    assert result["evidence_refs"][0]["content_hash"].startswith("sha256:")
    assert "agent_type" in result
    assert result["agent_type"] == "MCP"
    assert any(
        af["status"] in {"confirmed", "partially_confirmed"} and af["findings"][0]["evidence_refs"]
        for af in result["area_findings"]
    )


def test_mock_result_prioritizes_implementation_over_tests(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src" / "__tests__").mkdir(parents=True)
    (repo / "src" / "server.ts").write_text("export function serve() {}\n", encoding="utf-8")
    (repo / "src" / "__tests__" / "server.test.ts").write_text(
        "import { serve } from '../server'; test('serve', () => serve());\n",
        encoding="utf-8",
    )
    state: LegacyAnalysisState = {
        "local_repo_dir": str(repo),
        "repo_map": {
            "files": {
                "src/__tests__/server.test.ts": {
                    "definitions": ["serveTest"],
                    "references": ["test", "server", "tool", "mcp"],
                    "category": "test",
                },
                "src/server.ts": {
                    "definitions": ["serve"],
                    "references": ["server", "tool", "mcp"],
                    "category": "source",
                },
            }
        },
        "file_catalog": [
            {"path": "src/__tests__/server.test.ts", "category": "test"},
            {"path": "src/server.ts", "category": "source"},
        ],
    }

    result = _build_mock_result(state)

    assert result["evidence_refs"][0]["path"] == "src/server.ts"


def test_mock_result_prioritizes_core_server_over_cli_command_for_context_repos(tmp_path):
    repo = tmp_path / "repo"
    (repo / "packages" / "cli" / "src" / "commands").mkdir(parents=True)
    (repo / "packages" / "mcp" / "src").mkdir(parents=True)
    (repo / "packages" / "cli" / "src" / "commands" / "docs.ts").write_text(
        "export function docsCommand() { return 'docs'; }\n",
        encoding="utf-8",
    )
    (repo / "packages" / "mcp" / "src" / "server.ts").write_text(
        "export function createMcpServer() { return { tool: 'resolve-library-id' }; }\n",
        encoding="utf-8",
    )
    state: LegacyAnalysisState = {
        "local_repo_dir": str(repo),
        "repo_map": {
            "files": {
                "packages/cli/src/commands/docs.ts": {
                    "definitions": ["docsCommand"],
                    "references": ["docs", "context", "search", "api"],
                    "category": "source",
                },
                "packages/mcp/src/server.ts": {
                    "definitions": ["createMcpServer"],
                    "references": ["mcp", "server", "tool", "resolve-library-id"],
                    "category": "source",
                },
            }
        },
        "file_catalog": [
            {"path": "packages/cli/src/commands/docs.ts", "category": "source"},
            {"path": "packages/mcp/src/server.ts", "category": "source"},
        ],
    }

    result = _build_mock_result(state)
    refs_by_id = {ref["id"]: ref for ref in result["evidence_refs"]}
    execution = next(
        area for area in result["area_findings"] if area["area_id"] == "execution-flow"
    )
    first_execution_ref = execution["findings"][0]["evidence_refs"][0]

    assert result["evidence_refs"][0]["path"] == "packages/mcp/src/server.ts"
    assert refs_by_id[first_execution_ref]["path"] == "packages/mcp/src/server.ts"


def test_mock_result_never_marks_fallback_areas_confirmed(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "server.ts").write_text("export function serve() {}\n", encoding="utf-8")
    state: LegacyAnalysisState = {
        "local_repo_dir": str(repo),
        "repo_map": {
            "files": {
                "src/server.ts": {
                    "definitions": ["serve"],
                    "references": ["server"],
                    "category": "source",
                }
            }
        },
        "file_catalog": [{"path": "src/server.ts", "category": "source"}],
    }

    result = _build_mock_result(state)

    assert {area["status"] for area in result["area_findings"]} <= {
        "partially_confirmed",
        "unconfirmed",
        "not_applicable",
    }


def test_sanitize_ref_fixes_invalid_line_numbers():
    ref = {"line_start": 0, "line_end": -1}
    result = _sanitize_ref(ref)
    assert result["line_start"] is None
    assert result["line_end"] is None


def test_sanitize_ref_swaps_inverted_lines():
    ref = {"line_start": 10, "line_end": 5}
    result = _sanitize_ref(ref)
    assert result["line_start"] == 5
    assert result["line_end"] == 10


def test_sanitize_ref_keeps_valid_lines():
    ref = {"line_start": 3, "line_end": 8}
    result = _sanitize_ref(ref)
    assert result["line_start"] == 3
    assert result["line_end"] == 8


def test_area_explorer_with_mock_agent(monkeypatch):
    """Mock create_agent to return structured AreaExplorationResult."""
    import agenttrace.agents.analysis.nodes.area_explorer as ae_module

    mock_area_findings = [
        AreaFinding(
            area_id=aid,
            area_name=aname,
            status="confirmed",
            summary=f"{aname} 요약",
            findings=[],
            limitations=[],
            unresolved_questions=[],
        )
        for aid, aname in COMMON_ANALYSIS_AREAS
    ]
    mock_evidence_refs = [
        EvidenceRef(id="ref-1", source_type="code", path="src/main.py", description="main file"),
        EvidenceRef(id="ref-2", source_type="doc", path="README.md", description="readme"),
    ]
    mock_structured = AreaExplorationResult(
        area_findings=mock_area_findings,
        evidence_refs=mock_evidence_refs,
        agent_type="ToolUse",
    )

    mock_result = {"structured_response": mock_structured, "messages": []}

    mock_compiled = MagicMock()
    mock_compiled.invoke.return_value = mock_result

    mock_agent_builder = MagicMock()
    mock_agent_builder.return_value = mock_compiled

    monkeypatch.setattr(ae_module, "build_openai_analysis_model", lambda: MagicMock())
    monkeypatch.setattr(ae_module, "get_settings", lambda: MagicMock(openai_api_key="fake-key"))

    import langchain.agents

    monkeypatch.setattr(langchain.agents, "create_agent", mock_agent_builder)

    state: LegacyAnalysisState = {
        "run_id": "test-run",
        "readme": "# Test Repo\nA test repo.",
        "file_tree": [{"path": "src/main.py"}],
        "repo_map": {"files": {}},
        "file_catalog": [],
    }

    result = area_explorer(state)

    assert "area_findings" in result
    assert len(result["area_findings"]) == 8
    assert "agent_type" in result
    assert result["agent_type"] == "ToolUse"
    assert "evidence_refs" in result
    assert len(result["evidence_refs"]) == 2
    assert result["evidence_refs"][0]["id"] == "ref-1"
    assert "evidence_signals" in result
    assert len(result["evidence_signals"]) == 2
    assert "synthesis" in result
    assert result["synthesis"]["analysis_status"] == "completed"


def test_area_explorer_hydrates_agent_evidence_from_source_file(monkeypatch, tmp_path):
    """Agent evidence paths must be backed by actual source excerpts."""
    import agenttrace.agents.analysis.nodes.area_explorer as ae_module

    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "main.py").write_text(
        "def create_agent():\n    return {'tool': 'search'}\n",
        encoding="utf-8",
    )

    mock_area_findings = [
        AreaFinding.model_validate(
            {
                "area_id": aid,
                "area_name": aname,
                "status": "confirmed",
                "summary": f"{aname} 요약",
                "findings": [
                    {
                        "content": "소스 파일에서 agent 생성 흐름을 확인했다.",
                        "type": "fact",
                        "evidence_refs": ["ref-1"],
                    }
                ],
                "limitations": [],
                "unresolved_questions": [],
            }
        )
        for aid, aname in COMMON_ANALYSIS_AREAS
    ]
    mock_structured = AreaExplorationResult(
        area_findings=mock_area_findings,
        evidence_refs=[
            EvidenceRef(
                id="ref-1",
                source_type="code",
                path="src/main.py",
                description="main implementation",
            )
        ],
        agent_type="ToolUse",
    )

    mock_compiled = MagicMock()
    mock_compiled.invoke.return_value = {"structured_response": mock_structured, "messages": []}
    monkeypatch.setattr(ae_module, "build_openai_analysis_model", lambda: MagicMock())
    monkeypatch.setattr(ae_module, "get_settings", lambda: MagicMock(openai_api_key="fake-key"))

    import langchain.agents

    monkeypatch.setattr(langchain.agents, "create_agent", MagicMock(return_value=mock_compiled))

    result = area_explorer(
        {
            "run_id": "test-run",
            "local_repo_dir": str(repo),
            "readme": "# Test Repo",
            "file_tree": [{"path": "src/main.py"}],
            "repo_map": {
                "files": {
                    "src/main.py": {
                        "definitions": ["create_agent"],
                        "references": ["tool", "search"],
                        "category": "source",
                    }
                }
            },
            "file_catalog": [{"path": "src/main.py", "category": "source"}],
        }
    )

    assert "evidence_refs" in result
    ref = result["evidence_refs"][0]
    assert ref["content_excerpt"] == "def create_agent():\n    return {'tool': 'search'}"
    assert ref["line_start"] == 1
    assert ref["line_end"] == 2
    assert ref["content_hash"].startswith("sha256:")
    assert "content_excerpt" in ref
    assert "evidence_signals" in result
    assert result["evidence_signals"][0]["content_excerpt"] == ref["content_excerpt"]


def test_area_explorer_can_skip_agent_and_use_fallback(monkeypatch, tmp_path):
    import agenttrace.agents.analysis.nodes.area_explorer as ae_module

    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "server.ts").write_text(
        "export function createMcpServer() { return { tool: 'search' }; }\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENTTRACE_SKIP_AREA_AGENT", "1")
    monkeypatch.setattr(ae_module, "get_settings", lambda: MagicMock(openai_api_key="fake-key"))

    called = {"create_agent": False}

    def fail_create_agent(*args, **kwargs):
        called["create_agent"] = True
        raise AssertionError("create_agent should not be called")

    import langchain.agents

    monkeypatch.setattr(langchain.agents, "create_agent", fail_create_agent)

    result = area_explorer(
        {
            "run_id": "test-run",
            "local_repo_dir": str(repo),
            "repo_map": {
                "files": {
                    "src/server.ts": {
                        "definitions": ["createMcpServer"],
                        "references": ["tool", "search", "mcp"],
                        "category": "source",
                    }
                }
            },
            "file_catalog": [{"path": "src/server.ts", "category": "source"}],
        }
    )

    assert "evidence_refs" in result
    assert result["evidence_refs"]
    assert "agent_type" in result
    assert result["agent_type"] == "MCP"
    assert called["create_agent"] is False
