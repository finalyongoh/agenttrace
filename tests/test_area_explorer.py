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

    model = MagicMock()
    model.with_structured_output.return_value.invoke.return_value = mock_structured
    monkeypatch.setattr(ae_module, "build_openai_analysis_model", lambda: model)
    monkeypatch.setattr(ae_module, "get_settings", lambda: MagicMock(openai_api_key="fake-key"))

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
    model.bind_tools.assert_not_called()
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


def test_lookup_follows_calls_from_previous_reads_and_can_use_the_full_file(tmp_path):
    from agenttrace.agents.analysis.nodes.area_explorer import _follow_flow_locations

    files = {f"unit{i}.py": {} for i in range(5)}
    for path in files:
        (tmp_path / path).write_text("# available\n")
    (tmp_path / "unit0.py").write_text("# padding\n" * 1000 + "forward_to_unit4()\n")
    (tmp_path / "unit4.py").write_text("def forward_to_unit4():\n    return finish()\n")
    model = MagicMock()
    model.profile = {"max_input_tokens": 128000, "max_output_tokens": 16384}
    model.get_num_tokens.side_effect = len
    lookup = model.bind_tools.return_value.invoke
    lookup.side_effect = [
        MagicMock(
            tool_calls=[
                {"name": "read_file", "args": {"file_path": f"unit{i}.py"}} for i in range(4)
            ]
        ),
        MagicMock(
            tool_calls=[
                {
                    "name": "read_file",
                    "args": {"file_path": "unit4.py", "start_line": 2, "end_line": 2},
                }
            ]
        ),
    ]
    state: LegacyAnalysisState = {"local_repo_dir": str(tmp_path), "repo_map": {"files": files}}
    result = _follow_flow_locations(model, state, [])
    assert "forward_to_unit4()" in result and "unit3.py" in result and "return finish()" in result
    assert "forward_to_unit4()" in str(lookup.call_args_list[1])
    assert "def forward_to_unit4" not in result


def test_lookup_lists_paths_before_symbol_detail(tmp_path):
    from agenttrace.agents.analysis.nodes.area_explorer import _follow_flow_locations

    tags = [
        {"symbol_name": f"symbol_{i:03}", "line_start": i + 1, "tag_kind": "definition"}
        for i in range(100)
    ]
    files = {f"module_{i:03}.py": {"symbol_tags": tags} for i in range(120)}
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4096}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.return_value.tool_calls = []
    state: LegacyAnalysisState = {"local_repo_dir": str(tmp_path), "repo_map": {"files": files}}
    loaded = [("start.py", "# comment\n" * 100 + "find_the_worker(job)")]
    assert _follow_flow_locations(model, state, loaded) == ""
    assert "find_the_worker(job)" in str(model.bind_tools.return_value.invoke.call_args)
    assert "module_119.py" in str(model.bind_tools.return_value.invoke.call_args)
    model.bind_tools.return_value.invoke.assert_called_once()


def test_complete_preload_needs_no_source_lookup(tmp_path):
    from agenttrace.agents.analysis.nodes.area_explorer import _follow_flow_locations

    model = MagicMock()
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": {"files": {"main.py": {}}},
    }
    assert _follow_flow_locations(model, state, [("main.py", "print(123)")]) == ""
    model.bind_tools.assert_not_called()


def test_evidence_pointing_to_a_different_declaration_uses_named_definition(tmp_path):
    from agenttrace.agents.analysis.nodes.area_explorer import _hydrate_evidence_refs_from_source
    from agenttrace.agents.analysis.repo_map import build_repo_map

    source = "def unrelated(): pass\n\ndef dispatch(job):\n    return worker.submit(job)\n"
    (tmp_path / "engine.py").write_text(source)
    files = build_repo_map([{"path": "engine.py", "content": source}])["files"]
    ref = {
        "path": "engine.py",
        "symbol": "dispatch",
        "line_start": 1,
        "line_end": 1,
        "content_excerpt": "def unrelated(): pass",
    }
    result = _hydrate_evidence_refs_from_source(tmp_path, [ref], files)[0]
    assert result["line_start"] == 3 and result["line_end"] == 3
    assert result["content_excerpt"] == "def dispatch(job):"


def test_lookup_keeps_completed_reads_if_followup_fails(tmp_path):
    from agenttrace.agents.analysis.flow_context import follow_flow_locations

    (tmp_path / "one.py").write_text("answer()")
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4000}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.side_effect = [
        MagicMock(tool_calls=[{"name": "read_file", "args": {"file_path": "one.py"}}]),
        RuntimeError("offline"),
    ]
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": {"files": {"one.py": {}, "two.py": {}}},
    }
    assert "answer()" in follow_flow_locations(model, state, [])


def test_lookup_bounds_large_requested_body_by_remaining_model_context(tmp_path):
    from agenttrace.agents.analysis.flow_context import follow_flow_locations

    (tmp_path / "one.py").write_text("row()\n" * 8000)
    model = MagicMock()
    model.profile = {"max_input_tokens": 16000, "max_output_tokens": 4096}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.return_value.tool_calls = [
        {"name": "read_file", "args": {"file_path": "one.py"}}
    ]
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": {"files": {"one.py": {}}},
    }
    base = "x" * 1000
    result = follow_flow_locations(model, state, [], base)
    assert "row()" in result and result.endswith("[truncated]")
    assert len(base + result) < 16000 - 4096


def test_followup_renders_each_requested_line_once_even_for_overlapping_ranges(tmp_path):
    from agenttrace.agents.analysis.flow_context import follow_flow_locations

    (tmp_path / "flow.py").write_text("first()\nmiddle()\nlast()\n")
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4000}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.side_effect = [
        MagicMock(
            tool_calls=[
                {
                    "name": "read_file",
                    "args": {"file_path": "flow.py", "start_line": 2, "end_line": 2},
                }
            ]
        ),
        MagicMock(tool_calls=[{"name": "read_file", "args": {"file_path": "flow.py"}}]),
    ]
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": {"files": {"flow.py": {}}},
    }
    result = follow_flow_locations(model, state, [])
    assert all(result.count(line) == 1 for line in ("first()", "middle()", "last()"))
    assert "source starts at line 3" in result


def test_lookup_reads_declared_server_and_import_bound_calls_before_exploring(tmp_path):
    from agenttrace.agents.analysis.flow_context import follow_flow_locations
    from agenttrace.agents.analysis.repo_map import build_repo_map

    sources = {
        "Makefile": "run:\n\tuvicorn app.server:app\n",
        "app/server.py": "from engine import submit as execute\napp = execute()\n",
        "engine.py": "def submit(): return 'actual implementation'\n",
        "addon.py": "def submit(): return 'unrelated implementation'\n",
    }
    for path, content in sources.items():
        target = tmp_path / path
        target.parent.mkdir(exist_ok=True)
        target.write_text(content)
    repo_map = build_repo_map([{"path": p, "content": s} for p, s in sources.items()])
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4000}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.return_value.tool_calls = []
    state: LegacyAnalysisState = {"local_repo_dir": str(tmp_path), "repo_map": repo_map}
    result = follow_flow_locations(model, state, [("Makefile", sources["Makefile"])])
    assert "app = execute()" in result
    assert "actual implementation" in result
    assert "unrelated implementation" not in result


def test_lookup_uses_readme_example_with_import_alias_and_ignores_other_receiver(tmp_path):
    from agenttrace.agents.analysis.flow_context import follow_flow_locations
    from agenttrace.agents.analysis.repo_map import build_repo_map

    sources = {
        "engine.py": "def run(): return 'documented operation'\n",
        "addon.py": "def start(): return 'unrelated receiver'\n",
    }
    for path, content in sources.items():
        (tmp_path / path).write_text(content)
    repo_map = build_repo_map([{"path": p, "content": s} for p, s in sources.items()])
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4000}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.return_value.tool_calls = []
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": repo_map,
        "readme": "```python\nfrom engine import run as launch\nfrom addon import start\nlaunch()\nclient.start()\n```",
    }
    result = follow_flow_locations(model, state, [])
    assert "documented operation" in result
    assert "unrelated receiver" not in result


def test_lookup_uses_ranked_paths_to_read_source_without_treating_paths_as_evidence(tmp_path):
    from agenttrace.agents.analysis.flow_context import follow_flow_locations

    (tmp_path / "owner.py").write_text("def compute_score(): return 17\n")
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4000}
    model.get_num_tokens.side_effect = len
    lookup = model.bind_tools.return_value.invoke
    lookup.side_effect = [
        MagicMock(tool_calls=[{"name": "locate_files", "args": {"question": "compute_score"}}]),
        MagicMock(tool_calls=[{"name": "read_file", "args": {"file_path": "owner.py"}}]),
    ]
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": {"files": {"owner.py": {"definitions": ["compute_score"]}}},
    }
    result = follow_flow_locations(model, state, [])
    assert "def compute_score(): return 17" in result
    assert "Ranked paths" not in result
    assert "Ranked paths" in str(lookup.call_args_list[1])


@pytest.mark.parametrize("scope", ["file", "function"])
def test_last_lookup_passes_verified_snippets_to_analysis_but_not_path_only_hits(
    tmp_path, monkeypatch, scope
):
    import agenttrace.agents.analysis.nodes.area_explorer as explorer

    (tmp_path / "owner.py").write_text(
        "def fold_rows():\n    rows = []\n    rows.append(4)\n    rows.append(2)\n    rows.append(1)\n    return sorted(rows)\n"
    )
    (tmp_path / "fold_rows.py").write_text("# only a path match\n")
    model = MagicMock()
    model.profile = {"max_input_tokens": 32000, "max_output_tokens": 4000}
    model.get_num_tokens.side_effect = len
    model.bind_tools.return_value.invoke.side_effect = [
        MagicMock(tool_calls=[{"name": "locate_files", "args": {"question": "fold_rows"}}]),
        MagicMock(
            tool_calls=[
                {
                    "name": "locate_files",
                    "args": {"question": "fold_rows", "include_evidence": True, "scope": scope},
                }
            ]
        ),
    ]
    state: LegacyAnalysisState = {
        "local_repo_dir": str(tmp_path),
        "repo_map": {"files": {"owner.py": {"definitions": ["fold_rows"]}, "fold_rows.py": {}}},
    }
    # Begin with an unrelated preview; inspect the real structured-output prompt.
    (tmp_path / "entry.py").write_text("pass\n")
    monkeypatch.setattr(explorer, "_select_key_files", lambda _: [("entry.py", "pass\n")])
    monkeypatch.setattr(explorer, "get_settings", lambda: MagicMock(openai_api_key="test"))
    monkeypatch.setattr(explorer, "build_openai_analysis_model", lambda: model)
    model.with_structured_output.return_value.invoke.return_value = AreaExplorationResult(
        area_findings=[], evidence_refs=[], agent_type="Other"
    )
    explorer.area_explorer(state)
    prompt = model.with_structured_output.return_value.invoke.call_args.args[0]
    result = prompt.to_messages()[-1].content.split("Additional source windows:\n", 1)[1]
    assert "owner.py\n1: def fold_rows():\n2:     rows = []" in result
    if scope == "function":
        assert "6:     return sorted(rows)" in result
    assert "fold_rows.py" not in result


def test_citations_derive_hash_and_resolve_exact_source_against_the_snapshot(tmp_path):
    import hashlib

    from agenttrace.agents.analysis.nodes.area_explorer import _hydrate_evidence_refs_from_source
    from agenttrace.agents.analysis.source_inventory import SourceInventory

    body = "def save(item):\n    audit(item)\n    return store(item)\n"
    (tmp_path / "records.py").write_text(body)
    stale = {"path": "records.py", "content_hash": "invalid", "line_start": 2, "line_end": 2}
    matched, fabricated = _hydrate_evidence_refs_from_source(
        tmp_path,
        [
            {**stale, "content_excerpt": "return store(item)"},
            {**stale, "content_excerpt": "invented(item)"},
        ],
        {},
    )
    assert (matched["line_start"], matched["line_end"], matched["content_excerpt"]) == (
        3,
        3,
        "    return store(item)",
    )
    inventory = SourceInventory.from_directory(tmp_path, ["records.py"])
    assert all(not inventory.validate_evidence_ref(ref) for ref in (matched, fabricated))
    assert fabricated["content_excerpt"] == "    audit(item)"
    assert (
        matched["content_hash"]
        == fabricated["content_hash"]
        == "sha256:" + hashlib.sha256(body.encode()).hexdigest()
    )


def test_empty_snapshot_file_has_no_citable_lines(tmp_path):
    import hashlib

    from agenttrace.agents.analysis.nodes.area_explorer import _hydrate_evidence_refs_from_source

    (tmp_path / "empty.py").touch()
    ref = {
        "path": "empty.py",
        "content_hash": "stale",
        "line_start": 1,
        "line_end": 1,
        "content_excerpt": "code",
    }
    corrected = _hydrate_evidence_refs_from_source(tmp_path, [ref], {})[0]
    assert corrected["content_hash"] == "sha256:" + hashlib.sha256(b"").hexdigest()
    assert all(corrected[key] is None for key in ("line_start", "line_end", "content_excerpt"))
