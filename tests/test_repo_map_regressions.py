from pathlib import Path

import pytest

from agenttrace.agents.analysis.nodes.area_explorer import _select_key_files
from agenttrace.agents.analysis.nodes.build_repo_map import build_repo_map_node
from agenttrace.agents.analysis.repo_map import build_repo_map
from agenttrace.agents.analysis.repo_map_renderer import render_repo_map
from agenttrace.agents.analysis.symbol_extractor import extract_symbols_tree_sitter
from agenttrace.evaluation.repo_map import GoldSuite, evaluate_case


@pytest.mark.parametrize(
    "code",
    [
        "const worker = require('./worker'); worker.execute();",
        "var {execute: run} = require('./worker'); run();",
        "const run = require('./worker').execute; run();",
        "module.exports = require('./worker');",
        "require('./worker');",
        "const {require: customLoader} = loader; const worker = require('./worker');",
    ],
)
def test_literal_commonjs_dependencies_link_to_the_local_module(code):
    graph = build_repo_map(
        [
            {"path": "pkg/main.js", "content": code},
            {"path": "pkg/worker.js", "content": "exports.execute = function execute() {};"},
        ]
    )
    assert graph["edges"]["pkg/main.js"].get("pkg/worker.js", 0) > 0


@pytest.mark.parametrize(
    "code",
    [
        "// const worker = require('./worker');",
        """const text = "require('./worker')";""",
        "const worker = require(moduleName);",
        "function load(require) { return require('./worker'); }",
        "const require = customLoader; const worker = require('./worker');",
        "function require(name) {} const worker = require('./worker');",
        "const {require} = loader; const worker = require('./worker');",
        "const {loader: require} = custom; const worker = require('./worker');",
        "const [require] = loaders; const worker = require('./worker');",
        "export const require = customLoader; const worker = require('./worker');",
    ],
)
def test_nonliteral_or_shadowed_commonjs_text_is_not_a_static_module_dependency(code):
    graph = build_repo_map(
        [
            {"path": "pkg/main.js", "content": code},
            {"path": "pkg/worker.js", "content": "exports.execute = function execute() {};"},
        ]
    )
    assert "pkg/worker.js" not in graph["edges"]["pkg/main.js"]


def test_commonjs_external_binding_prevents_bare_name_fallback_to_a_local_function():
    graph = build_repo_map(
        [
            {"path": "main.js", "content": "const client = require('external'); client.process();"},
            {"path": "local.js", "content": "function process() {}"},
        ]
    )
    assert "local.js" not in graph["edges"]["main.js"]


@pytest.mark.parametrize(
    "pattern",
    [
        "{process = fallback}",
        "{execute: process = fallback}",
        "{nested: {process}}",
    ],
)
def test_commonjs_destructuring_defaults_and_nested_bindings_block_external_fallback(pattern):
    graph = build_repo_map(
        [
            {"path": "main.js", "content": f"const {pattern} = require('external'); process();"},
            {"path": "local.js", "content": "function process() {}"},
        ]
    )
    assert "local.js" not in graph["edges"]["main.js"]


@pytest.mark.parametrize(
    ("path", "code", "names"),
    [
        ("app.ts", "export const start = () => helper();", {"start"}),
        ("app.js", "export const start = () => helper();", {"start"}),
        ("App.java", "class App { static void main() { helper(); } }", {"App", "main"}),
        ("main.rs", "fn main() { helper(); }", {"main"}),
    ],
)
def test_supported_grammars_extract_real_definition_locations(path, code, names):
    tags = extract_symbols_tree_sitter(path, code)
    located = {
        tag.symbol_name for tag in tags if tag.tag_kind == "definition" and tag.line_start > 0
    }
    assert names <= located


def test_unused_definitions_are_not_fabricated_cross_file_references():
    result = build_repo_map(
        [
            {"path": "one.py", "content": "def process():\n    return 1\n"},
            {"path": "two.py", "content": "def process():\n    return 2\n"},
        ]
    )
    assert "two.py" not in result["edges"]["one.py"]
    assert "one.py" not in result["edges"]["two.py"]


def test_external_import_does_not_link_to_a_same_named_local_function():
    result = build_repo_map(
        [
            {
                "path": "app.py",
                "content": "from external import process\ndef main():\n    process()\n",
            },
            {"path": "local.py", "content": "def process():\n    return 1\n"},
        ]
    )
    assert "local.py" not in result["edges"]["app.py"]


def test_relative_python_alias_import_resolves_inside_the_package():
    result = build_repo_map(
        [
            {
                "path": "pkg/app.py",
                "content": "from .worker import execute as run\ndef main():\n    run()\n",
            },
            {"path": "pkg/worker.py", "content": "def execute():\n    return 1\n"},
            {"path": "other/worker.py", "content": "def execute():\n    return 2\n"},
        ]
    )
    assert result["edges"]["pkg/app.py"].get("pkg/worker.py", 0) > 0
    assert "other/worker.py" not in result["edges"]["pkg/app.py"]


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("app.py", "import external as client\ndef main():\n    client.process()\n"),
        ("app.py", "import external.sub\ndef main():\n    external.sub.process()\n"),
        (
            "app.ts",
            "import * as client from 'external';\nexport function main() { client.process(); }\n",
        ),
    ],
)
def test_external_module_alias_does_not_resolve_by_bare_method_name(path, code):
    result = build_repo_map(
        [
            {"path": path, "content": code},
            {"path": "local.py", "content": "def process():\n    return 1\n"},
        ]
    )
    assert "local.py" not in result["edges"][path]


def test_renamed_typescript_reexport_resolves_to_original_definition():
    result = build_repo_map(
        [
            {
                "path": "main.ts",
                "content": "import { publicRun as run } from './facade';\nrun();\n",
            },
            {"path": "facade.ts", "content": "export { execute as publicRun } from './worker';\n"},
            {"path": "worker.ts", "content": "export function execute() {}\n"},
        ]
    )
    assert result["edges"]["main.ts"].get("facade.ts", 0) > 0
    assert result["edges"]["main.ts"].get("worker.ts", 0) > 0


def test_python_submodule_import_preserves_package_and_submodule_dependencies():
    result = build_repo_map(
        [
            {"path": "main.py", "content": "from pkg import worker\n"},
            {"path": "pkg/__init__.py", "content": ""},
            {"path": "pkg/worker.py", "content": "def execute():\n    return 1\n"},
        ]
    )
    assert result["edges"]["main.py"].get("pkg/__init__.py", 0) > 0
    assert result["edges"]["main.py"].get("pkg/worker.py", 0) > 0


@pytest.mark.parametrize("extension", ["py", "ts"])
def test_same_named_namespace_calls_preserve_both_reexport_targets(extension):
    if extension == "py":
        main = "import facade_a as a\nimport facade_b as b\ndef main():\n    a.execute()\n    b.execute()\n"
        facade = "from worker_{suffix} import execute\n"
        worker = "def execute():\n    return 1\n"
    else:
        main = "import * as a from './facade_a';\nimport * as b from './facade_b';\na.execute(); b.execute();\n"
        facade = "export {{ execute }} from './worker_{suffix}';\n"
        worker = "export function execute() {{ return 1; }}\n".format()
    result = build_repo_map(
        [
            {"path": f"main.{extension}", "content": main},
            *[
                {"path": f"facade_{suffix}.{extension}", "content": facade.format(suffix=suffix)}
                for suffix in ("a", "b")
            ],
            *[{"path": f"worker_{suffix}.{extension}", "content": worker} for suffix in ("a", "b")],
        ]
    )
    edges = result["edges"][f"main.{extension}"]
    assert edges.get(f"worker_a.{extension}", 0) > 0
    assert edges.get(f"worker_b.{extension}", 0) > 0


def test_rust_self_module_is_relative_to_logical_module_not_file_directory():
    result = build_repo_map(
        [
            {
                "path": "src/foo.rs",
                "content": "mod child;\nuse self::child::execute;\nfn run() { execute(); }\n",
            },
            {"path": "src/foo/child.rs", "content": "pub fn execute() {}\n"},
            {"path": "src/child.rs", "content": "pub fn execute() {}\n"},
        ]
    )
    assert result["edges"]["src/foo.rs"].get("src/foo/child.rs", 0) > 0
    assert "src/child.rs" not in result["edges"]["src/foo.rs"]


def test_render_preserves_high_ranked_file_before_large_symbol_inventory():
    rendered = render_repo_map(
        {f"utils.py::helper_{i}": 1.0 for i in range(800)},
        file_ranks={"main.py": 0.9, "utils.py": 0.1},
        max_tokens=4096,
    )
    assert "main.py" in rendered.splitlines()
    assert "utils.py" in rendered.splitlines()


def test_node_preserves_tags_and_renders_files_without_definitions(tmp_path):
    (tmp_path / "main.ts").write_text("import { execute } from './facade';\nexecute();\n")
    (tmp_path / "facade.ts").write_text("export { execute } from './worker';\n")
    (tmp_path / "worker.ts").write_text("export function execute() {}\n")
    result = build_repo_map_node(
        {
            "local_repo_dir": str(tmp_path),
            "source_files": [{"path": path} for path in ("main.ts", "facade.ts", "worker.ts")],
        }
    )
    assert result.get("symbol_tags")
    rendered = result.get("repo_map_render", "").splitlines()
    assert {"main.ts", "facade.ts", "worker.ts"} <= set(rendered)


def test_context_skips_oversize_candidate_and_loads_critical_file(tmp_path):
    (tmp_path / "big.py").write_text("x" * 500)
    (tmp_path / "small.py").write_text("def main(): pass\n")
    (tmp_path / "settings.json").write_text("{}")
    selected = _select_key_files(
        {
            "local_repo_dir": str(tmp_path),
            "critical_config_paths": ["settings.json"],
            "repo_map": {
                "files": {"big.py": {}, "small.py": {}, "settings.json": {}},
                "definition_ranks": {"big.py::big": 0.9, "small.py::main": 0.1},
            },
        },
        max_files=4,
        max_chars=100,
    )
    assert {path for path, _ in selected} == {"settings.json", "small.py"}


def test_context_does_not_fill_root_slots_with_test_callers(tmp_path):
    sources = [
        {"path": "main.py", "content": "from core import execute\ndef main():\n    execute()\n"},
        {"path": "core.py", "content": "def execute():\n    return 1\n"},
        *[
            {
                "path": f"tests/test_{i}.py",
                "content": "from core import execute\ndef test_run():\n    execute()\n",
            }
            for i in range(4)
        ],
    ]
    for source in sources:
        path = tmp_path / source["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source["content"])
    selected = _select_key_files(
        {"local_repo_dir": str(tmp_path), "repo_map": build_repo_map(sources)}, max_files=2
    )
    assert {path for path, _ in selected} == {"main.py", "core.py"}


GOLD = GoldSuite.model_validate_json(
    (Path(__file__).parent / "fixtures/repo_map_gold/v1.json").read_bytes()
)


@pytest.mark.parametrize("case", GOLD.cases, ids=lambda case: case.id)
def test_gold_structural_dependencies_and_required_context_are_preserved(case):
    result = evaluate_case(case)
    assert result["definitions"]["missing"] == []
    assert result["definitions"]["unexpected"] == []
    assert result["edges"]["missing"] == []
    assert result["edges"]["unexpected"] == []
    assert result["context"]["missing_files"] == []
    assert result["context"]["render_missing_files"] == []


def test_preload_keeps_runtime_config_and_implementation_among_many_roots(tmp_path):
    paths = ["Makefile", "src/main.py", "src/engine.py", *[f"examples/ex{i}.py" for i in range(8)]]
    workflows = [f".github/workflows/ci{i}.yml" for i in range(4)]
    for path in paths + workflows:
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("# available")
    files = {path: {"category": "source"} for path in paths}
    edges = {
        path: {"src/engine.py": 1}
        for path in paths
        if path.endswith(".py") and path != "src/engine.py"
    }
    result = dict(
        _select_key_files(
            {
                "repo_map": {
                    "files": files,
                    "edges": edges,
                    "definition_ranks": {"src/engine.py::Engine": 1.0},
                },
                "local_repo_dir": str(tmp_path),
                "critical_config_paths": workflows + ["Makefile"],
            },
            max_files=5,
        )
    )
    assert {"Makefile", "src/main.py", "src/engine.py"} <= result.keys()


def test_preload_keeps_entire_ranked_source_when_it_fits(tmp_path):
    code = "# real source\n" * 900 + "entry.run()\n"
    (tmp_path / "app.py").write_text(code)
    result = _select_key_files(
        {"local_repo_dir": str(tmp_path), "repo_map": {"files": {"app.py": {}}}}
    )
    assert result == [("app.py", code)]
