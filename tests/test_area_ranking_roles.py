import pytest

from agenttrace.agents.analysis.area_ranking import blend_area_scores
from agenttrace.agents.analysis.repo_map import AREA_SEEDS, build_repo_map


def _scores(sources, area, structural):
    result = build_repo_map(sources)
    return blend_area_scores(result["files"], structural, area, seeds=AREA_SEEDS[area], weight=0.75)


@pytest.mark.parametrize("manifest", ["go.mod", "pyproject.toml", "package.json"])
def test_root_manifest_beats_incidental_configuration_helpers(manifest):
    scores = _scores(
        [
            {"path": manifest, "content": ""},
            {"path": "support/runtime.py", "content": "def getEnvConfig():\n    return 1\n"},
        ],
        "configuration-and-deployment",
        {manifest: 0.1, "support/runtime.py": 0.9},
    )
    assert scores[manifest] > scores["support/runtime.py"]


def test_project_configuration_beats_deployment_status_script_with_settings_class():
    scores = _scores(
        [
            {"path": "pyproject.toml", "content": ""},
            {
                "path": "scripts/deploy_status.py",
                "content": "class Settings:\n    pass\ndef main():\n    return 1\n",
            },
        ],
        "configuration-and-deployment",
        {"pyproject.toml": 0.1, "scripts/deploy_status.py": 0.9},
    )
    assert scores["pyproject.toml"] > scores["scripts/deploy_status.py"]


def test_public_request_send_pipeline_beats_technology_named_adapter_and_cli():
    scores = _scores(
        [
            {
                "path": "runtime/client.py",
                "content": "class Client:\n    def request(self):\n        return self.send()\n    def send(self):\n        return 1\n",
            },
            {
                "path": "runtime/transports/asgi.py",
                "content": "class ASGITransport:\n    def handle_async_request(self):\n        return 1\n",
            },
            {"path": "runtime/main.py", "content": "def main():\n    return 1\n"},
        ],
        "execution-flow",
        {"runtime/client.py": 0.2, "runtime/transports/asgi.py": 0.2, "runtime/main.py": 0.6},
    )
    assert max(scores, key=lambda path: scores[path]) == "runtime/client.py"


def test_private_helpers_do_not_receive_public_orchestration_bonus():
    scores = _scores(
        [
            {
                "path": "lib/client.py",
                "content": "class Client:\n    def request(self):\n        return self.send()\n    def send(self):\n        return 1\n",
            },
            {
                "path": "lib/worker.py",
                "content": "def _request():\n    return _send()\ndef _send():\n    return 1\n",
            },
        ],
        "execution-flow",
        {"lib/client.py": 0.2, "lib/worker.py": 0.8},
    )
    assert scores["lib/client.py"] > scores["lib/worker.py"]


def test_schema_transport_class_name_alone_is_not_an_executable_adapter():
    scores = _scores(
        [
            {"path": "pkg/models/http.py", "content": "class HTTPTransport:\n    pass\n"},
            {
                "path": "pkg/adapters/http.py",
                "content": "class HTTPTransport:\n    def connect(self):\n        return 1\n",
            },
        ],
        "tools-and-integrations",
        {"pkg/models/http.py": 0.99, "pkg/adapters/http.py": 0.01},
    )
    assert scores["pkg/adapters/http.py"] > scores["pkg/models/http.py"]


@pytest.mark.parametrize(
    ("extension", "worker", "entry"),
    [
        (
            "ts",
            "export class Worker { private run() { return 1; } private execute() { return 1; } }",
            "export function main() { return 1; }",
        ),
        (
            "py",
            "def outer():\n    def run():\n        return 1\n    def execute():\n        return 1\n    return run\n",
            "def main():\n    return 1\n",
        ),
        ("go", "package pkg\nfunc run() {}\nfunc execute() {}\n", "package pkg\nfunc main() {}\n"),
    ],
)
def test_private_or_nested_declarations_do_not_displace_public_entry(extension, worker, entry):
    worker_path, main_path = f"pkg/worker.{extension}", f"pkg/main.{extension}"
    scores = _scores(
        [{"path": worker_path, "content": worker}, {"path": main_path, "content": entry}],
        "execution-flow",
        {worker_path: 0.5, main_path: 0.5},
    )
    assert scores[main_path] > scores[worker_path]


def test_constructor_and_unrelated_normalizer_do_not_establish_transport_operations():
    from agenttrace.agents.analysis.area_ranking import explain_area_relevance

    result = build_repo_map(
        [
            {
                "path": "models/http.py",
                "content": "class HTTPTransport:\n    def __init__(self):\n        pass\ndef normalize():\n    return 1\n",
            }
        ]
    )
    detail = explain_area_relevance(result["files"], "tools-and-integrations", set())[
        "models/http.py"
    ]
    assert detail["role_bonus"] == 0


@pytest.mark.parametrize(
    ("path", "code", "expected"),
    [
        (
            "client.py",
            "class Client:\n    def request(self): pass\n    def send(self): pass\n",
            {"request", "send"},
        ),
        ("client.ts", "export class Client { request() {} send() {} }", {"request", "send"}),
        ("client.go", "package client\nfunc Request() {}\nfunc Send() {}\n", {"Request", "Send"}),
        ("client.rs", "pub fn request() {}\npub fn send() {}\n", {"request", "send"}),
        (
            "Client.java",
            "public class Client { public void request() {} public void send() {} }",
            {"request", "send"},
        ),
    ],
)
def test_public_scope_evidence_is_retained_across_supported_grammars(path, code, expected):
    from agenttrace.agents.analysis.symbol_extractor import extract_public_callables

    assert expected <= set(extract_public_callables(path, code))


def test_visibility_cache_is_invalidated_when_same_path_content_changes():
    from agenttrace.agents.analysis.symbol_extractor import extract_public_callables

    path = "changing.ts"
    assert extract_public_callables(path, "export class Worker { private run() {} }") == []
    assert "run" in extract_public_callables(path, "export class Worker { run() {} }")
    assert extract_public_callables(path, "export class Worker { private run() {} }") == []


def test_server_run_loop_beats_transport_callback_module():
    scores = _scores(
        [
            {
                "path": "pkg/server/server.py",
                "content": "class Server:\n    def run(self):\n        return self.handle_request()\n    def handle_request(self):\n        return 1\n",
            },
            {
                "path": "pkg/server/asgi_transport.py",
                "content": "class ASGITransport:\n    def handle_async_request(self):\n        return 1\ndef run_app():\n    return 1\n",
            },
        ],
        "execution-flow",
        {"pkg/server/server.py": 0.5, "pkg/server/asgi_transport.py": 0.5},
    )
    assert scores["pkg/server/server.py"] > scores["pkg/server/asgi_transport.py"]


def test_executable_transport_beats_class_only_protocol_hub():
    scores = _scores(
        [
            {
                "path": "pkg/types.py",
                "content": "class ClientRequest: pass\nclass CallToolResult: pass\nclass Tool: pass\nclass Completion: pass\n",
            },
            {
                "path": "pkg/client/http.py",
                "content": "class HTTPTransport:\n    def connect(self):\n        return 1\n",
            },
        ],
        "tools-and-integrations",
        {"pkg/types.py": 0.99, "pkg/client/http.py": 0.01},
    )
    assert scores["pkg/client/http.py"] > scores["pkg/types.py"]
