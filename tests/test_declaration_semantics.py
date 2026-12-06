import pytest

from agenttrace.agents.analysis.area_ranking import blend_area_scores, explain_area_relevance
from agenttrace.agents.analysis.repo_map import AREA_SEEDS, build_repo_map
from agenttrace.agents.analysis.symbol_extractor import (
    extract_public_callables,
    extract_symbols_tree_sitter,
)


@pytest.mark.parametrize("decorator", ["property", "cached_property", "functools.cached_property"])
def test_accessors_are_definitions_without_becoming_request_operations(decorator):
    code = f"class Failure(Exception):\n    @{decorator}\n    def request(self): return None\n"
    tags = extract_symbols_tree_sitter("pkg/failures.py", code)
    assert any(t.symbol_name == "request" and t.tag_kind == "definition" for t in tags)
    assert "request" not in extract_public_callables("pkg/failures.py", code)


@pytest.mark.parametrize(
    "code",
    [
        "public abstract class Adapter { public abstract void read(); public abstract void write(); }",
        "public abstract class Adapter { public abstract void read(); public Adapter wrap() { return new Adapter() { public void read() {} }; } }",
        "public abstract class Adapter { public abstract void read(); private class Hidden extends Adapter { public void read() {} } }",
        "public abstract class Adapter { public abstract void read(); private Object worker = new Worker() { public void read() {} }; }",
    ],
)
def test_abstract_or_nested_io_does_not_establish_an_executable_boundary(code):
    graph = build_repo_map([{"path": "pkg/Adapter.java", "content": code}])
    detail = explain_area_relevance(
        graph["files"], "tools-and-integrations", AREA_SEEDS["tools-and-integrations"]
    )
    assert detail["pkg/Adapter.java"]["role_bonus"] == 0
    assert "read" in extract_public_callables("pkg/Adapter.java", code)


def test_real_public_concrete_adapter_still_has_io_evidence():
    graph = build_repo_map(
        [
            {
                "path": "pkg/Adapter.java",
                "content": "public class Adapter { public void read() {} public void write() {} }",
            }
        ]
    )
    detail = explain_area_relevance(
        graph["files"], "tools-and-integrations", AREA_SEEDS["tools-and-integrations"]
    )
    assert detail["pkg/Adapter.java"]["role_bonus"] > 0


@pytest.mark.parametrize(
    "content",
    [
        "pub struct Injected; impl FromRequestContext for Injected { fn from_request_context(parts: &Parts) { parts.extensions_mut().insert(1); } }",
        "pub struct Injected; impl<S> FromRequestContext<S> for Injected { fn from_request_context(state: &S) { Inner::from_ref(state); } }",
    ],
)
def test_native_request_context_dataflow_is_state_evidence(content):
    graph = build_repo_map(
        [
            {"path": "pkg/bridge.rs", "content": content},
            {"path": "pkg/cache.rs", "content": "pub fn normalize() {}"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "state-and-storage",
        seeds=AREA_SEEDS["state-and-storage"],
        weight=0.75,
    )
    assert scores["pkg/bridge.rs"] > scores["pkg/cache.rs"]
    assert "FromRequestContext" not in graph["files"]["pkg/bridge.rs"]["definitions"]


@pytest.mark.parametrize(
    "content",
    [
        "pub struct Injected; // impl FromRequestContext for Injected { fn read() { parts.extensions_mut(); } }",
        'pub struct Injected; impl FromRequestContext for Injected { fn read() { println!("extensions_mut"); } }',
        "pub struct Codec; impl FromPayload for Codec { fn read() { parts.extensions_mut(); } }",
    ],
)
def test_unrelated_traits_and_comments_are_not_state_injection_proof(content):
    graph = build_repo_map([{"path": "pkg/bridge.rs", "content": content}])
    detail = explain_area_relevance(
        graph["files"], "state-and-storage", AREA_SEEDS["state-and-storage"]
    )
    assert detail["pkg/bridge.rs"]["role_bonus"] == 0


def test_one_method_helper_does_not_receive_a_full_public_boundary_bonus():
    graph = build_repo_map(
        [
            {
                "path": "pkg/engine.py",
                "content": "class Engine:\n    def start(self): pass\n    def stop(self): pass\n    def reset(self): pass\n",
            },
            {"path": "pkg/helpers.py", "content": "class Helper:\n    def normalize(self): pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/engine.py": 0.1, "pkg/helpers.py": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/engine.py"] > scores["pkg/helpers.py"]


def test_self_hosted_cli_consumer_does_not_displace_its_library_boundary():
    graph = build_repo_map(
        [
            {
                "path": "pkg/engine.py",
                "content": "class Engine:\n    def start(self): pass\n    def stop(self): pass\n    def reset(self): pass\n",
            },
            {
                "path": "pkg/cli.py",
                "content": "import pkg\nimport pkg.engine\nclass Commands:\n    def invoke(self): pass\n    def parse(self): pass\n    def dispatch(self): pass\n",
            },
            {"path": "pkg/__init__.py", "content": ""},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/engine.py": 0.1, "pkg/cli.py": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/engine.py"] > scores["pkg/cli.py"]


def test_primary_cli_module_remains_competitive_without_self_hosted_import_evidence():
    graph = build_repo_map(
        [
            {
                "path": "pkg/cli.py",
                "content": "import external\nclass Commands:\n    def invoke(self): pass\n    def parse(self): pass\n    def dispatch(self): pass\n",
            },
            {"path": "pkg/helpers.py", "content": "class Helper:\n    def normalize(self): pass\n"},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        {"pkg/cli.py": 0.1, "pkg/helpers.py": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/cli.py"] > scores["pkg/helpers.py"]


def test_property_dependencies_can_support_real_module_composition():
    graph = build_repo_map(
        [
            {
                "path": "pkg/app.py",
                "content": "class Container:\n    @property\n    def middlewares(self): return []\n    def add_route(self): pass\n",
            },
            {
                "path": "pkg/helpers.py",
                "content": "class Client:\n    def read(self): pass\n    def write(self): pass\n",
            },
        ]
    )
    assert "middlewares" not in graph["files"]["pkg/app.py"]["public_callables"]
    scores = blend_area_scores(
        graph["files"],
        {"pkg/app.py": 0.1, "pkg/helpers.py": 0.9},
        "architecture-and-modules",
        seeds=AREA_SEEDS["architecture-and-modules"],
        weight=0.75,
    )
    assert scores["pkg/app.py"] > scores["pkg/helpers.py"]


def test_declared_absolute_submodule_import_preserves_dependency_without_a_call():
    graph = build_repo_map(
        [
            {"path": "pkg/main.py", "content": "import pkg.engine\n"},
            {"path": "pkg/__init__.py", "content": ""},
            {"path": "pkg/engine.py", "content": "def execute(): pass\n"},
        ]
    )
    assert graph["edges"]["pkg/main.py"].get("pkg/engine.py", 0) > 0


def test_concrete_io_evidence_is_not_weakened_by_physical_namespace_depth():
    code = "class HTTPTransport:\n    def connect(self): pass\n"
    graph = build_repo_map(
        [
            {"path": "pkg/bridge.py", "content": code},
            {"path": "pkg/one/two/three/bridge.py", "content": code},
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "tools-and-integrations",
        seeds=AREA_SEEDS["tools-and-integrations"],
        weight=0.75,
    )
    assert scores["pkg/bridge.py"] == scores["pkg/one/two/three/bridge.py"]


def test_concrete_rust_trait_dispatch_retains_executable_io_evidence():
    code = "pub trait Transport { fn send(&self); } pub struct Connector; impl Transport for Connector { fn send(&self) {} }"
    graph = build_repo_map([{"path": "pkg/transport.rs", "content": code}])
    detail = explain_area_relevance(
        graph["files"], "tools-and-integrations", AREA_SEEDS["tools-and-integrations"]
    )
    assert detail["pkg/transport.rs"]["role_bonus"] > 0
    assert "send" in extract_public_callables("pkg/transport.rs", code)  # The public contract.


@pytest.mark.parametrize("trait", ["foreign::Transport", "foreign::Transport<State>"])
def test_qualified_foreign_trait_does_not_invent_a_local_same_named_dependency(trait):
    graph = build_repo_map(
        [
            {
                "path": "src/adapter.rs",
                "content": f"pub struct Adapter; impl {trait} for Adapter {{ fn send(&self) {{}} }}",
            },
            {"path": "src/local.rs", "content": "pub trait Transport { fn send(&self); }"},
        ]
    )
    assert graph["edges"].get("src/adapter.rs", {}).get("src/local.rs", 0) == 0
    assert trait.split("<")[0] in graph["files"]["src/adapter.rs"]["references"]


@pytest.mark.parametrize(
    "trait,method", [("IntoResponse", "into_response"), ("FromRequest", "from_request")]
)
def test_slice_conversion_inside_context_trait_is_not_application_state(trait, method):
    code = f"pub struct Buffer(u8); impl {trait} for Buffer {{ fn {method}(self) -> Vec<u8> {{ std::slice::from_ref(&self.0).to_vec() }} }}"
    graph = build_repo_map([{"path": "pkg/buffer.rs", "content": code}])
    detail = explain_area_relevance(
        graph["files"], "state-and-storage", AREA_SEEDS["state-and-storage"]
    )
    assert detail["pkg/buffer.rs"]["role_bonus"] == 0


@pytest.mark.parametrize(
    "binding", ["def property(fn): return fn", "property = ordinary", "from custom import property"]
)
def test_shadowed_property_decorator_remains_an_ordinary_public_method(binding):
    code = binding + "\nclass Transport:\n    @property\n    def connect(self): return None\n"
    assert "connect" in extract_public_callables("pkg/transport.py", code)


@pytest.mark.parametrize(
    "forward,backward",
    [("serialize", "deserialize"), ("encode", "decode"), ("marshal", "unmarshal")],
)
def test_bidirectional_conversion_delegation_distinguishes_an_extension_adapter(forward, backward):
    code = f"public class Adapter {{ public void read() {{ decoder.{backward}(); }} public void write() {{ encoder.{forward}(); }} }}"
    graph = build_repo_map(
        [
            {"path": "pkg/extension.java", "content": code},
            {
                "path": "pkg/primitive.java",
                "content": "public class Adapter { public void read() {} public void write() {} }",
            },
        ]
    )
    scores = blend_area_scores(
        graph["files"],
        dict.fromkeys(graph["files"], 0.5),
        "tools-and-integrations",
        seeds=AREA_SEEDS["tools-and-integrations"],
        weight=0.75,
    )
    assert scores["pkg/extension.java"] > scores["pkg/primitive.java"]


@pytest.mark.parametrize(
    "body",
    [
        'public void read() { log("serialize deserialize"); } public void write() {}',
        "public void read() {} public void write() {} private void helper() { codec.serialize(); codec.deserialize(); }",
        "public void read() { codec.deserialize(); } public void write() {}",
        "public void read() { Runnable unused = () -> { codec.serialize(); codec.deserialize(); }; } public void write() {}",
    ],
)
def test_unexecuted_private_or_one_way_conversion_is_not_a_bidirectional_extension(body):
    graph = build_repo_map(
        [{"path": "pkg/Adapter.java", "content": "public class Adapter { " + body + " }"}]
    )
    detail = explain_area_relevance(
        graph["files"], "tools-and-integrations", AREA_SEEDS["tools-and-integrations"]
    )
    assert detail["pkg/Adapter.java"]["role_bonus"] == 4.0


def test_property_setter_remains_an_accessor():
    code = "class C:\n    @property\n    def request(self): return 1\n    @request.setter\n    def request(self, value): pass\n"
    assert "request" not in extract_public_callables("pkg/accessors.py", code)


def test_two_public_operations_retain_a_type_boundary_without_a_constructor():
    code = "class Routes:\n    def find(self): pass\n    def insert(self): pass\n"
    graph = build_repo_map([{"path": "pkg/index.py", "content": code}])
    detail = explain_area_relevance(
        graph["files"], "architecture-and-modules", AREA_SEEDS["architecture-and-modules"]
    )
    assert detail["pkg/index.py"]["role_bonus"] == 6.0
