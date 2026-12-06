import pytest

from agenttrace.agents.analysis.area_ranking import blend_area_scores, explain_area_relevance
from agenttrace.agents.analysis.repo_map import AREA_SEEDS, build_repo_map
from agenttrace.agents.analysis.symbol_extractor import (
    extract_public_callables,
    extract_symbols_tree_sitter,
)


def test_http_route_verbs_do_not_establish_key_value_storage_role():
    graph = build_repo_map(
        [
            {
                "path": "pkg/routes.py",
                "content": "class Routes:\n    def get(self): pass\n    def put(self): pass\n    def delete(self): pass\n    def post(self): pass\n    def patch(self): pass\n",
            },
            {
                "path": "pkg/state.py",
                "content": "class State:\n    def get(self): pass\n    def put(self): pass\n    def delete(self): pass\n",
            },
        ]
    )
    details = explain_area_relevance(
        graph["files"], "state-and-storage", AREA_SEEDS["state-and-storage"]
    )
    assert details["pkg/routes.py"]["role_bonus"] == 0
    assert details["pkg/state.py"]["role_bonus"] > 0


def test_local_variable_named_after_role_does_not_promote_an_execution_module():
    graph = build_repo_map(
        [
            {
                "path": "pkg/normalize.js",
                "content": "function normalize() { var server = 1; var dispatch = 2; var request = 3; var index = 4; return index; }",
            },
            {"path": "pkg/start.js", "content": "export function run() {}"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/start.js"] > scores["pkg/normalize.js"]


def test_module_binding_keeps_role_evidence_when_local_bindings_are_ignored():
    graph = build_repo_map(
        [
            {"path": "pkg/entry.js", "content": "export const dispatch = callback;"},
            {
                "path": "pkg/normalize.js",
                "content": "function normalize() { var dispatch = 1; return dispatch; }",
            },
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/entry.js"] > scores["pkg/normalize.js"]


@pytest.mark.parametrize(
    ("path", "code", "expected"),
    [
        (
            "pkg/entry.js",
            "exports = module.exports = createEngine; function createEngine() {}",
            {"createEngine"},
        ),
        (
            "pkg/runtime.js",
            "var app = exports = module.exports = {}; app.handle = function handle() {};",
            {"handle"},
        ),
        ("pkg/entry.ts", "export const dispatch = () => 1;", {"dispatch"}),
        ("pkg/protocol.py", "class Endpoint:\n    def __call__(self): pass\n", {"__call__"}),
        ("pkg/protocol.rs", "pub trait Endpoint { fn call(&self); }", {"call"}),
        ("pkg/Endpoint.java", "public interface Endpoint { void call(); }", {"call"}),
        (
            "pkg/late.ts",
            "class Engine { request() {} send() {} } export { Engine as PublicEngine };",
            {"request", "send"},
        ),
        ("pkg/late.js", "function dispatch() {} export { dispatch };", {"dispatch"}),
        (
            "pkg/fields.ts",
            "class Engine { request = () => 1; fetch = () => 2; } export { Engine };",
            {"request", "fetch"},
        ),
    ],
)
def test_native_public_entrypoints_include_language_protocol_and_export_forms(path, code, expected):
    assert expected <= set(extract_public_callables(path, code))


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("pkg/private.py", "class _Private:\n    def __call__(self): pass\n"),
        ("pkg/private.rs", "trait Endpoint { fn call(&self); }"),
        ("pkg/private.js", "var app = {}; app.handle = function handle() {};"),
        ("pkg/private.js", "function outer() { exports.handle = function handle() {}; }"),
        ("pkg/private.js", "const module = {}; module.exports = function handle() {};"),
        ("pkg/private.js", "const {module} = loader; module.exports = function handle() {};"),
        (
            "pkg/private.js",
            "var api = exports = module.exports = {}; api = {}; api.handle = function handle() {};",
        ),
        (
            "pkg/private.ts",
            "export class Engine { private request = () => 1; protected fetch = () => 2; }",
        ),
    ],
)
def test_private_or_nested_export_looking_text_does_not_establish_public_entry(path, code):
    assert not extract_public_callables(path, code)


def test_named_commonjs_function_expression_has_a_native_definition_location():
    tags = extract_symbols_tree_sitter("pkg/runtime.js", "exports.handle = function handle() {};")
    assert any(
        t.symbol_name == "handle" and t.tag_kind == "definition" and t.line_start == 1 for t in tags
    )


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("pkg/sessionstore.py", "class SessionStore:\n    def load(self): pass\n"),
        ("pkg/records.py", "class Records:\n    def load(self): pass\n    def save(self): pass\n"),
    ],
)
def test_native_container_names_and_persistence_pairs_retain_state_role(path, content):
    graph = build_repo_map(
        [
            {"path": path, "content": content},
            {"path": "pkg/cache.py", "content": "def normalize(): pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {path: 0.1, "pkg/cache.py": 0.9},
        "state-and-storage",
        seeds=AREA_SEEDS["state-and-storage"],
        weight=0.75,
    )
    assert scores[path] > scores["pkg/cache.py"]


@pytest.mark.parametrize(
    ("path", "content"),
    [
        (
            "pkg/client_exceptions.py",
            "class ClientError(Exception): pass\nclass ServerError(Exception): pass\n",
        ),
        ("cmd/inspect/main.go", "package main\ntype Command struct {}\nfunc Run() {}\n"),
    ],
)
def test_public_library_boundary_precedes_exception_collections_and_auxiliary_commands(
    path, content
):
    graph = build_repo_map(
        [
            {
                "path": "pkg/kernel.go",
                "content": "package pkg\ntype Engine struct {}\nfunc New() Engine { return Engine{} }\n",
            },
            {"path": path, "content": content},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/kernel.go"] > scores[path]


def test_public_interface_contract_precedes_internal_type_utility():
    graph = build_repo_map(
        [
            {
                "path": "pkg/Boundary.java",
                "content": "public interface Boundary { void create(); }",
            },
            {
                "path": "pkg/internal/Types.java",
                "content": "public class Types { public void normalize() {} }",
            },
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/Boundary.java"] > scores["pkg/internal/Types.java"]


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("pkg/entry.py", "class Endpoint:\n    def __call__(self): pass\n"),
        ("pkg/service.rs", "pub trait Service { fn call(&self); }"),
    ],
)
def test_public_callable_protocol_is_execution_evidence(path, content):
    graph = build_repo_map(
        [
            {"path": path, "content": content},
            {"path": "pkg/requests.py", "content": "def normalize(): pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores[path] > scores["pkg/requests.py"]


def test_exported_application_factory_is_an_execution_entrypoint():
    graph = build_repo_map(
        [
            {
                "path": "pkg/factory.js",
                "content": "module.exports = createApplication; function createApplication() {}",
            },
            {"path": "pkg/request.js", "content": "function normalize() {}"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/factory.js"] > scores["pkg/request.js"]


def test_crate_module_facade_is_architecture_evidence_without_local_function_bodies():
    graph = build_repo_map(
        [
            {"path": "pkg/src/lib.rs", "content": "pub mod alpha; pub mod beta;"},
            {"path": "pkg/src/helpers.rs", "content": "pub fn Base() {}"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/src/lib.rs"] > scores["pkg/src/helpers.rs"]


def test_protocol_operation_pairs_are_stronger_than_an_incidental_model_name():
    graph = build_repo_map(
        [
            {
                "path": "pkg/boundary.py",
                "content": "class Protocol:\n    def call_tool(self): pass\n    def list_tools(self): pass\n    def get_prompt(self): pass\n    def list_prompts(self): pass\n",
            },
            {"path": "pkg/model.py", "content": "class Model: pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "agent-and-llm",
        seeds=AREA_SEEDS["agent-and-llm"],
        weight=0.75,
    )
    assert scores["pkg/boundary.py"] > scores["pkg/model.py"]


def test_protocol_names_without_public_operation_pairs_receive_no_orchestration_bonus():
    graph = build_repo_map(
        [
            {
                "path": "pkg/boundary.py",
                "content": "class Protocol:\n    def _call_tool(self): pass\n    def _list_tools(self): pass\n    def _get_prompt(self): pass\n    def _list_prompts(self): pass\n",
            }
        ]
    )
    detail = explain_area_relevance(graph["files"], "agent-and-llm", AREA_SEEDS["agent-and-llm"])
    assert detail["pkg/boundary.py"]["role_bonus"] == 0


def test_native_name_resolution_is_a_network_integration_boundary():
    graph = build_repo_map(
        [
            {
                "path": "pkg/resolver.py",
                "content": "class NameResolver:\n    def resolve(self): pass\n    def close(self): pass\n",
            },
            {"path": "pkg/client.py", "content": "class Client: pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "tools-and-integrations",
        seeds=AREA_SEEDS["tools-and-integrations"],
        weight=0.75,
    )
    assert scores["pkg/resolver.py"] > scores["pkg/client.py"]


@pytest.mark.parametrize("area", ["execution-flow", "architecture-and-modules"])
def test_composing_public_runtime_modules_precedes_a_narrow_request_wrapper(area):
    graph = build_repo_map(
        [
            {
                "path": "pkg/container.py",
                "content": "class Container:\n    def __call__(self): pass\n    def mount(self): pass\n    def add_route(self): pass\n",
            },
            {"path": "pkg/requests.py", "content": "class Connection:\n    def read(self): pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        area,
        seeds=AREA_SEEDS[area],
        weight=0.75,
    )
    assert scores["pkg/container.py"] > scores["pkg/requests.py"]


def test_mutable_settings_control_api_is_state_evidence():
    graph = build_repo_map(
        [
            {
                "path": "pkg/options.js",
                "content": "exports.set = function set() {}; exports.enable = function enable() {}; exports.disable = function disable() {};",
            },
            {"path": "pkg/other.js", "content": "function normalize() {}"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/options.js": 0.1, "pkg/other.js": 0.9},
        "state-and-storage",
        seeds=AREA_SEEDS["state-and-storage"],
        weight=0.75,
    )
    assert scores["pkg/options.js"] > scores["pkg/other.js"]


def test_public_state_owning_type_precedes_a_logging_dependency_hub_in_architecture():
    graph = build_repo_map(
        [
            {
                "path": "pkg/records.py",
                "content": "class Records:\n    def get(self): pass\n    def put(self): pass\n    def delete(self): pass\n",
            },
            {
                "path": "pkg/logging.py",
                "content": "class Logger:\n    def info(self): pass\n    def error(self): pass\n",
            },
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/records.py": 0.1, "pkg/logging.py": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/records.py"] > scores["pkg/logging.py"]


def test_exported_request_module_is_a_public_architecture_boundary():
    graph = build_repo_map(
        [
            {"path": "pkg/request.js", "content": "exports.header = function header() {};"},
            {"path": "pkg/helpers.js", "content": "exports.normalize = function normalize() {};"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/request.js": 0.1, "pkg/helpers.js": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/request.js"] > scores["pkg/helpers.js"]


def test_native_capability_registry_outranks_a_model_filename():
    graph = build_repo_map(
        [
            {
                "path": "pkg/registry.py",
                "content": "class ToolRegistry:\n    def add_tool(self): pass\n    def get_tool(self): pass\n    def list_tools(self): pass\n",
            },
            {"path": "pkg/models.py", "content": "class Empty: pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "agent-and-llm",
        seeds=AREA_SEEDS["agent-and-llm"],
        weight=0.75,
    )
    assert scores["pkg/registry.py"] > scores["pkg/models.py"]


def test_typed_rust_module_facade_precedes_a_leaf_dependency():
    graph = build_repo_map(
        [
            {
                "path": "pkg/src/entry/mod.rs",
                "content": "mod alpha; mod beta; pub struct Container; impl Container { pub fn build() {} }",
            },
            {
                "path": "pkg/src/leaf.rs",
                "content": "pub struct Leaf; impl Leaf { pub fn normalize() {} }",
            },
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/src/entry/mod.rs": 0.1, "pkg/src/leaf.rs": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/src/entry/mod.rs"] > scores["pkg/src/leaf.rs"]


@pytest.mark.parametrize(
    "content",
    [
        "def run_application(): pass\n",
        "class Runner:\n    def setup(self): pass\n    def cleanup(self): pass\n",
        "class Client:\n    def request(self): pass\n    def get(self): pass\n    def post(self): pass\n",
        "def command(): pass\ndef group(): pass\ndef option(): pass\n",
    ],
)
def test_public_lifecycle_and_registration_apis_precede_a_request_named_helper(content):
    graph = build_repo_map(
        [
            {"path": "pkg/boundary.py", "content": content},
            {"path": "pkg/request.py", "content": "def normalize(): pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/boundary.py"] > scores["pkg/request.py"]


def test_native_router_registration_is_execution_evidence():
    graph = build_repo_map(
        [
            {
                "path": "pkg/routes.go",
                "content": "package pkg\ntype Router struct {}\nfunc (r *Router) Handle() {}\nfunc (r *Router) Group() {}\nfunc (r *Router) Use() {}\n",
            },
            {"path": "pkg/handler.go", "content": "package pkg\nfunc Normalize() {}\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "execution-flow",
        seeds=AREA_SEEDS["execution-flow"],
        weight=0.75,
    )
    assert scores["pkg/routes.go"] > scores["pkg/handler.go"]


def test_package_initializer_uses_its_logical_module_name_for_integration_role():
    graph = build_repo_map(
        [
            {"path": "pkg/http/__init__.py", "content": "def connect(): pass\n"},
            {"path": "pkg/client.py", "content": "class Client: pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "tools-and-integrations",
        seeds=AREA_SEEDS["tools-and-integrations"],
        weight=0.75,
    )
    assert scores["pkg/http/__init__.py"] > scores["pkg/client.py"]


def test_request_property_and_cookie_mutators_are_not_an_http_request_facade():
    graph = build_repo_map(
        [
            {
                "path": "pkg/models.py",
                "content": "class Envelope:\n    @property\n    def request(self): pass\nclass Jar:\n    def get(self): pass\n    def delete(self): pass\n",
            }
        ]
    )
    detail = explain_area_relevance(graph["files"], "execution-flow", AREA_SEEDS["execution-flow"])
    assert detail["pkg/models.py"]["role_bonus"] == 0
