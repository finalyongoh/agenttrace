from agenttrace.agents.analysis.react_tools import create_react_tools


def test_read_file_tool_returns_content(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "agent.ts").write_text("export function createAgent() { return true; }")

    tools = create_react_tools(tmp_path, {}, [])
    read_file = tools[0]
    result = read_file.invoke({"file_path": "src/agent.ts"})
    assert "createAgent" in result


def test_read_file_tool_returns_error_for_missing_file(tmp_path):
    tools = create_react_tools(tmp_path, {}, [])
    read_file = tools[0]
    result = read_file.invoke({"file_path": "nonexistent.ts"})
    assert "not found" in result.lower() or "error" in result.lower()


def test_search_code_tool_finds_matches(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "agent.ts").write_text("export function createAgent() {\n  tool.call();\n}")
    (tmp_path / "src" / "utils.ts").write_text("export function helper() { return 42; }")

    repo_map = {
        "files": {
            "src/agent.ts": {
                "definitions": ["createAgent"],
                "references": ["call"],
                "category": "source",
            },
            "src/utils.ts": {"definitions": ["helper"], "references": [], "category": "source"},
        }
    }
    tools = create_react_tools(tmp_path, repo_map, [])
    search_code = tools[1]
    result = search_code.invoke({"query": "createAgent"})
    assert "src/agent.ts" in result
    assert "createAgent" in result


def test_search_code_tool_searches_actual_source_without_symbol_match(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "agent.ts").write_text(
        "export const runtime = { transport: 'stdio' };\n",
        encoding="utf-8",
    )

    repo_map = {
        "files": {
            "src/agent.ts": {"definitions": [], "references": [], "category": "source"},
        }
    }
    tools = create_react_tools(tmp_path, repo_map, [])
    search_code = tools[1]
    result = search_code.invoke({"query": "transport"})
    assert "src/agent.ts:1" in result
    assert "transport" in result


def test_search_code_tool_includes_evidence_shape(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "agent.ts").write_text(
        "export function createAgent() { return true; }\n",
        encoding="utf-8",
    )

    repo_map = {
        "files": {"src/agent.ts": {"definitions": [], "references": [], "category": "source"}}
    }
    tools = create_react_tools(tmp_path, repo_map, [])
    search_code = tools[1]

    result = search_code.invoke({"query": "createAgent"})

    assert "content_hash=sha256:" in result
    assert "line_start=1" in result
    assert "line_end=1" in result
    assert "content_excerpt=" in result


def test_list_symbols_tool_returns_definitions(tmp_path):
    repo_map = {
        "files": {
            "src/agent.ts": {
                "definitions": ["Agent", "createAgent"],
                "references": ["tool", "call"],
                "category": "source",
            },
        }
    }
    tools = create_react_tools(tmp_path, repo_map, [])
    list_symbols = tools[2]
    result = list_symbols.invoke({"file_path": "src/agent.ts"})
    assert "Agent" in result
    assert "createAgent" in result
    assert "source" in result


def test_get_structure_map_tool_returns_overview(tmp_path):
    repo_map = {
        "files": {
            "src/agent.ts": {"definitions": ["Agent"], "references": [], "category": "source"},
            "Dockerfile": {"definitions": [], "references": [], "category": "critical_config"},
        },
        "definition_ranks": {"src/agent.ts::Agent": 0.9},
    }
    tools = create_react_tools(tmp_path, repo_map, [])
    get_structure_map = tools[3]
    result = get_structure_map.invoke({})
    assert "src/agent.ts" in result
    assert "Dockerfile" in result
    assert "Agent" in result


def test_read_file_truncates_large_files(tmp_path):
    (tmp_path / "large.ts").write_text("x" * 60000)
    tools = create_react_tools(tmp_path, {}, [])
    read_file = tools[0]
    result = read_file.invoke({"file_path": "large.ts"})
    assert "truncated" in result.lower()


def test_path_traversal_blocked(tmp_path):
    (tmp_path / "secret.txt").write_text("password123")
    tools = create_react_tools(tmp_path, {}, [])
    read_file = tools[0]
    result = read_file.invoke({"file_path": "../secret.txt"})
    assert "traversal" in result.lower() or "error" in result.lower()


def test_read_file_can_follow_search_into_truncated_body(tmp_path):
    (tmp_path / "large.py").write_text("# padding\n" * 1200 + "dispatch(event)\n")
    read = create_react_tools(tmp_path, {}, [])[0]
    assert "dispatch" not in read.invoke({"file_path": "large.py"})
    assert "dispatch(event)" in read.invoke({"file_path": "large.py", "start_line": 1201})
    assert "dispatch" not in read.invoke({"file_path": "large.py"})


def test_read_file_supports_inclusive_line_ranges(tmp_path):
    (tmp_path / "main.py").write_text("first\nsecond\nthird\n")
    read = create_react_tools(tmp_path, {}, [])[0]
    assert read.invoke({"file_path": "main.py", "start_line": 2, "end_line": 2}) == "second\n"
    assert "Error" in read.invoke({"file_path": "main.py", "start_line": 3, "end_line": 1})


def test_locate_implementation_orders_definition_before_repeated_consumers(tmp_path):
    sources = {
        "core.py": "def resolve_layout(box):\n    return box\n",
        "demo.py": "from core import resolve_layout\n" + "resolve_layout(box)\n" * 30,
        "unrelated.py": "def render(): pass\n",
    }
    for path, content in sources.items():
        (tmp_path / path).write_text(content)
    files = {p: {"definitions": ["resolve_layout"] if p == "core.py" else []} for p in sources}
    tool = {t.name: t for t in create_react_tools(tmp_path, {"files": files}, [])}["locate_files"]
    result = tool.invoke({"question": "Why does resolve_layout return this box?"})
    assert result.splitlines()[0] == "core.py"
    assert "demo.py" in result.splitlines()
    assert "unrelated.py" not in result.splitlines()
    assert not tool.invoke({"question": "  "}).strip().endswith(".py")


def test_localize_and_read_cannot_follow_out_of_snapshot_symlink(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "outside.py").write_text("def unrelated_export(): return 9\n")
    (root / "bad.py").symlink_to(tmp_path / "outside.py")
    (root / "good.py").write_text("def unrelated_export(): return 5\n")
    files = {
        p: {"definitions": ["unrelated_export"]} for p in ("bad.py", "good.py", "../outside.py")
    }
    tools = {t.name: t for t in create_react_tools(root, {"files": files}, [])}
    result = tools["locate_files"].invoke({"question": "unrelated_export"})
    assert result == "good.py"
    assert (
        tools["read_file"].invoke({"file_path": result, "start_line": 1, "end_line": 1})
        == "def unrelated_export(): return 5\n"
    )
    assert "traversal" in tools["read_file"].invoke({"file_path": "bad.py"}).lower()


def test_locate_files_can_show_source_at_distinctive_code_beyond_header(tmp_path):
    source = (
        "import os\n"
        + "# general setup\n" * 210
        + "def merge_ranges():\n    raise ValueError('disjoint range boundary')\n"
    )
    (tmp_path / "merge.py").write_text(source)
    (tmp_path / "application.py").write_text("from merge import merge_ranges\nmerge_ranges()\n")
    files = {"merge.py": {"definitions": ["merge_ranges"]}, "application.py": {}}
    tool = {t.name: t for t in create_react_tools(tmp_path, {"files": files}, [])}["locate_files"]
    result = tool.invoke(
        {"question": "merge_ranges fails on disjoint range boundary", "include_evidence": True}
    )
    assert "merge.py" in result
    assert "213:     raise ValueError('disjoint range boundary')" in result
    assert "1: import os" not in result


def test_rank_discounts_incidental_matches_spread_through_a_large_file(tmp_path):
    (tmp_path / "catalog.py").write_text("delta sync\n" * 3 + "entry\n" * 200)
    (tmp_path / "worker.py").write_text("delta sync\ndelta sync\n")
    tool = create_react_tools(tmp_path, {"files": {"catalog.py": {}, "worker.py": {}}}, [])[-1]
    assert tool.invoke({"question": "delta sync"}).splitlines() == ["worker.py", "catalog.py"]


def test_function_search_delivers_the_declaration_and_its_body(tmp_path):
    source = (
        "def reset():\n    pass\n\n"
        "def transform(values):\n"
        + "    # preparation\n" * 15
        + "    return compress_payload(values)\n"
    )
    (tmp_path / "ops.py").write_text(source)
    tool = create_react_tools(tmp_path, {"files": {"ops.py": {}}}, [])[-1]
    result = tool.invoke(
        {"question": "compress_payload", "include_evidence": True, "scope": "function"}
    )
    assert "ops.py\n4: def transform(values):" in result


def test_function_search_falls_back_on_files_with_no_supported_declarations(tmp_path):
    (tmp_path / "task.md").write_text("Start with the replay command\n")
    tool = create_react_tools(tmp_path, {"files": {"task.md": {}}}, [])[-1]
    args = {"question": "replay command", "include_evidence": True}
    assert tool.invoke({**args, "scope": "function"}) == tool.invoke(args)
