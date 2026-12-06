"""Combine structural centrality with deterministic analysis-area relevance."""

from __future__ import annotations

import math
import re
from pathlib import PurePosixPath

from agenttrace.agents.analysis.nodes.build_file_catalog import _classify_file

DEFAULT_RELEVANCE_WEIGHT = 0.75
ROLE_TOKEN_ALIASES: dict[str, str] = {"db": "database", "tx": "transaction"}

# Area vocabulary describes code roles, never repositories, gold paths or queries.
AREA_ROLE_TERMS: dict[str, set[str]] = {
    "project-purpose": {"readme", "overview", "purpose", "about"},
    "execution-flow": {
        "main",
        "index",
        "cli",
        "server",
        "handler",
        "command",
        "cmd",
        "execute",
        "run",
        "dispatch",
        "request",
        "send",
        "fetch",
        "compose",
    },
    "architecture-and-modules": {
        "architecture",
        "module",
        "modules",
        "package",
        "app",
        "application",
        "core",
        "base",
        "router",
        "scaffold",
        "types",
        "models",
        "command",
        "transport",
        "request",
        "response",
    },
    "agent-and-llm": {
        "agent",
        "llm",
        "mcp",
        "tool",
        "tools",
        "prompt",
        "prompts",
        "sampling",
        "model",
    },
    "tools-and-integrations": {
        "tool",
        "tools",
        "integration",
        "integrations",
        "adapter",
        "adapters",
        "transport",
        "transports",
        "http",
        "stdio",
        "sse",
        "asgi",
        "wsgi",
        "completion",
        "completions",
        "shell",
        "bash",
        "zsh",
        "fish",
        "powershell",
        "provider",
        "client",
        "connector",
        "resolver",
        "dns",
        "socket",
        "websocket",
    },
    "state-and-storage": {
        "state",
        "store",
        "storage",
        "session",
        "sessions",
        "context",
        "cookie",
        "cache",
        "database",
        "transaction",
        "memory",
    },
    "configuration-and-deployment": {
        "config",
        "configuration",
        "settings",
        "deploy",
        "deployment",
        "docker",
        "dockerfile",
        "workflow",
        "workflows",
        "build",
        "compiler",
        "tsconfig",
        "pyproject",
        "package",
        "mod",
    },
    "examples-and-tests": {
        "test",
        "tests",
        "spec",
        "specs",
        "example",
        "examples",
        "fixture",
        "fixtures",
        "demo",
    },
}


def _tokens(text: str) -> set[str]:
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    words: set[str] = set(re.findall(r"[a-z0-9]+", text.lower()))
    tokens: set[str] = {
        word[:-1]
        if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us"))
        else word
        for word in words
    }
    return {ROLE_TOKEN_ALIASES.get(word, word) for word in tokens}


def _paired_api(names: set[str], opening: str, closing: str) -> bool:
    def suffixes(prefix: str) -> set[str]:
        return {
            name[len(prefix) :].replace("_", "").lower()
            for name in names
            if name.lower().startswith(prefix)
            and len(name) > len(prefix)
            and (name[len(prefix)].isupper() or name[len(prefix)] == "_")
        }

    return bool(suffixes(opening) & suffixes(closing))


def area_relevance(files: dict[str, dict], area: str, seeds: set[str]) -> dict[str, float]:
    return {
        path: detail["score"] for path, detail in explain_area_relevance(files, area, seeds).items()
    }


def explain_area_relevance(files: dict[str, dict], area: str, seeds: set[str]) -> dict[str, dict]:
    """Return the actual scorer's bounded features, not a parallel approximation."""
    terms = _tokens(" ".join(AREA_ROLE_TERMS.get(area, set()) | seeds))
    relevance = {}
    for path, data in files.items():
        parsed = PurePosixPath(path)
        tags = [tag for tag in data.get("symbol_tags", []) if tag.get("tag_kind") == "definition"]
        native_types = [
            tag
            for tag in tags
            if tag.get("symbol_kind") in {"class", "struct", "type", "interface", "trait", "enum"}
            and tag.get("line_start", 0) > 0
            and not tag["symbol_name"].startswith("_")
        ]
        native_source = parsed.suffix in {
            ".py",
            ".ts",
            ".tsx",
            ".js",
            ".jsx",
            ".go",
            ".rs",
            ".java",
        }
        name = parsed.stem if native_source else parsed.name
        if (parsed.suffix == ".rs" and parsed.stem == "mod") or parsed.name == "__init__.py":
            name = parsed.parent.name
        name_tokens = _tokens(name)
        for tag in native_types:
            if tag["symbol_name"].lower() == parsed.stem.lower():
                name_tokens |= _tokens(tag["symbol_name"])
        name_matches = name_tokens & terms
        directory_matches = _tokens(str(parsed.parent)) & terms
        name_hits = len(name_matches)
        directory_hits = len(directory_matches)
        role_definitions = (
            {
                tag["symbol_name"]
                for tag in tags
                if tag.get("symbol_kind") != "variable" and tag.get("line_start", 0) > 0
            }
            if "symbol_tags" in data
            else data.get("definitions", [])
        )
        definition_tokens = set().union(*(_tokens(name) for name in role_definitions))
        definition_matches = definition_tokens & terms
        if area == "architecture-and-modules":
            definition_matches.discard("type")
        definition_hits = len(definition_matches)
        word_score = 4.0 * name_hits + directory_hits + 2.0 * definition_hits
        canonical_category = _classify_file(path)
        callables = {
            tag["symbol_name"]
            for tag in tags
            if tag.get("symbol_kind")
            in {"function", "method", "private_function", "private_method", "trait_method"}
            and tag.get("line_start", 0) > 0
        }
        boundary_callables = {
            tag["symbol_name"]
            for tag in tags
            if tag.get("symbol_kind") in {"function", "method", "trait_method"}
            and tag.get("line_start", 0) > 0
        }
        class_tokens = set().union(*(_tokens(tag["symbol_name"]) for tag in native_types))
        public_callables = set(data.get("public_callables", []))
        public_names = {name.lower() for name in public_callables}
        public_stages = public_names & {
            "main",
            "run",
            "execute",
            "dispatch",
            "request",
            "send",
            "fetch",
            "serve",
        }
        role_bonus = 0.0
        reasons = []
        if area == "agent-and-llm":
            operations = {re.sub(r"[^a-z]", "", method.lower()) for method in public_callables}
            if {"calltool", "listtools", "getprompt", "listprompts"} <= operations:
                role_bonus = 6.0
                reasons.append("public-tool-prompt-protocol")
            elif any(
                {f"add{kind}", f"get{kind}", f"list{kind}s"} <= operations
                for kind in ("tool", "prompt")
            ):
                role_bonus = 4.0
                reasons.append("public-capability-registry")
        if area == "architecture-and-modules":
            if native_types and public_callables:
                explicit_contract = any(
                    tag["symbol_kind"] in {"interface", "trait"} for tag in native_types
                )
                construction_api = bool(public_names & {"new", "create", "build"})
                role_bonus = (
                    6.0
                    if explicit_contract or construction_api or len(public_callables) >= 2
                    else 2.0
                )
                reasons.append("native-public-type-boundary")
                if parsed.name in {"lib.rs", "mod.rs"} and len(data.get("imports", [])) >= 2:
                    role_bonus += 6.0
                    reasons.append("native-typed-module-facade")
            elif public_callables and parsed.suffix in {".js", ".jsx", ".ts", ".tsx"}:
                role_bonus = 6.0
                reasons.append("native-exported-function-module")
            elif parsed.name == "lib.rs" and len(data.get("imports", [])) >= 2:
                role_bonus = 6.0
                reasons.append("native-crate-module-boundary")
            if native_types and (
                {"commit", "rollback"} <= public_names
                or (
                    {"get", "put", "delete"} <= public_names
                    and len(public_names & {"post", "patch", "head", "options"}) < 2
                )
                or {"load", "save"} <= public_names
                or {"set", "enable", "disable"} <= public_names
            ):
                role_bonus += 6.0
                reasons.append("public-owned-state-boundary")
        if (
            area == "configuration-and-deployment"
            and canonical_category == "critical_config"
            and not native_source
        ):
            role_bonus = 6.0 if len(parsed.parts) == 1 else 3.0
            reasons.append("canonical-configuration-artifact")
        elif (
            area == "configuration-and-deployment"
            and native_source
            and callables
            and _tokens(name)
            and _tokens(name) <= _tokens("config configuration settings")
        ):
            # Configuration objects/loaders are peers of declarative manifests;
            # a helper merely mentioning config/env supplies no module-role evidence.
            role_bonus = 6.0
            reasons.append("native-runtime-configuration-module")
        if area == "execution-flow":
            if len(public_stages) >= 2:
                role_bonus = 6.0
                reasons.append("public-multistage-execution-api")
            elif "run" in public_stages and "server" in (_tokens(name) | class_tokens):
                role_bonus = 6.0
                reasons.append("server-run-loop")
            elif _paired_api(public_callables, "from", "to"):
                role_bonus = 6.0
                reasons.append("public-bidirectional-conversion-api")
            elif "__call__" in public_callables or (
                native_types and public_names & {"call", "invoke"}
            ):
                role_bonus = 6.0
                reasons.append("public-callable-protocol-entry")
            elif any(
                _tokens(method) & {"create", "build", "new"}
                and (_tokens(method) | class_tokens)
                & {"application", "app", "engine", "router", "server", "client"}
                for method in public_callables
            ):
                role_bonus = 6.0
                reasons.append("public-runtime-factory")
            elif (
                {"setup", "cleanup"} <= public_names
                or {"start", "stop"} <= public_names
                or {"startup", "shutdown"} <= public_names
                or any(
                    "run" in _tokens(method)
                    and _tokens(method) & {"app", "application", "server", "engine"}
                    for method in public_callables
                )
            ):
                role_bonus = 6.0
                reasons.append("public-runtime-lifecycle")
            elif {"request", "get", "post"} <= public_names:
                role_bonus = 6.0
                reasons.append("public-http-request-api")
            elif {"command", "group", "option"} <= public_names:
                role_bonus = 6.0
                reasons.append("public-command-registration-api")
            elif {"handle", "group", "use"} <= public_names and class_tokens & {
                "router",
                "route",
                "group",
            }:
                role_bonus = 6.0
                reasons.append("public-route-registration-api")
        if area == "state-and-storage":
            implemented_traits = [
                _tokens(tag["symbol_name"])
                for tag in data.get("symbol_tags", [])
                if tag.get("tag_kind") == "reference"
                and tag.get("symbol_kind") == "trait"
                and tag.get("line_start", 0) > 0
            ]
            request_trait = any({"from", "request"} <= tokens for tokens in implemented_traits)
            context_trait = request_trait or any(
                {"into", "response"} <= tokens for tokens in implemented_traits
            )
            context_dataflow = set(data.get("references", [])) & {
                "extensions",
                "extensions_mut",
                "from_extensions",
            }
            typed_state_conversion = request_trait and any(
                tag.get("symbol_kind") == "qualified"
                and tag["symbol_name"].endswith("::from_ref")
                and tag["symbol_name"].split("::")[-2][:1].isupper()
                for tag in data.get("symbol_tags", [])
                if tag.get("tag_kind") == "reference"
            )
            if native_types and context_trait and (context_dataflow or typed_state_conversion):
                role_bonus = 6.0
                reasons.append("native-request-state-injection")
            elif {"commit", "rollback"} <= public_names:
                role_bonus = 6.0
                reasons.append("public-transaction-lifecycle")
            elif {"get", "put", "delete"} <= public_names and len(
                public_names & {"post", "patch", "head", "options"}
            ) < 2:
                role_bonus = 6.0
                reasons.append("public-key-value-storage-api")
            elif _paired_api(public_callables, "begin", "end"):
                role_bonus = 6.0
                reasons.append("public-balanced-scope-api")
            elif {"load", "save"} <= public_names:
                role_bonus = 6.0
                reasons.append("public-state-persistence-api")
            elif {"set", "enable", "disable"} <= public_names:
                role_bonus = 6.0
                reasons.append("public-mutable-settings-api")
        operation_tokens = _tokens(" ".join(public_callables))
        dependency_tokens = set().union(
            *(_tokens(tag["symbol_name"]) for tag in tags if tag.get("symbol_kind") == "property")
        )
        composition_terms = {"mount", "merge", "nest", "route", "middleware"}
        if (
            area in {"execution-flow", "architecture-and-modules"}
            and native_types
            and operation_tokens & composition_terms
            and len((operation_tokens | dependency_tokens) & composition_terms) >= 2
        ):
            role_bonus += 6.0
            reasons.append("public-runtime-module-composition")
        if (
            area == "tools-and-integrations"
            and any(
                _tokens(name)
                & {
                    "connect",
                    "handle",
                    "read",
                    "write",
                    "send",
                    "receive",
                    "request",
                    "stream",
                    "open",
                    "close",
                    "client",
                    "server",
                    "completion",
                    "complete",
                    "gen",
                    "resolve",
                }
                for name in boundary_callables
            )
            and (
                (_tokens(path) | class_tokens)
                & {
                    "adapter",
                    "adapters",
                    "transport",
                    "transports",
                    "http",
                    "stdio",
                    "sse",
                    "asgi",
                    "wsgi",
                    "completion",
                    "completions",
                    "connector",
                    "resolver",
                    "dns",
                    "socket",
                    "websocket",
                }
            )
        ):
            role_bonus = 4.0
            reasons.append("executable-integration-boundary")
            delegated_calls = {
                tag["symbol_name"]
                for tag in data.get("symbol_tags", [])
                if tag.get("tag_kind") == "reference"
                and tag.get("symbol_kind") == "public_member_call"
            }
            if any(
                {forward, backward} <= delegated_calls
                for forward, backward in (
                    ("serialize", "deserialize"),
                    ("encode", "decode"),
                    ("marshal", "unmarshal"),
                )
            ):
                role_bonus += 2.0
                reasons.append("public-bidirectional-conversion-delegation")
        multiplier = 1.0
        category = data.get("category", "source")
        segments = {part.lower() for part in parsed.parts[:-1]}
        is_example = bool(
            segments
            & {"example", "examples", "docs", "docs_src", "demo", "demos", "bench", "benchmarks"}
        )
        path_tokens = _tokens(path)
        is_test = canonical_category == "test" or bool(
            path_tokens & {"test", "tests", "testing", "testclient", "fixture", "fixtures"}
        )
        if area != "examples-and-tests" and (is_test or is_example):
            multiplier *= 0.1
        if area == "architecture-and-modules" and segments & {"cmd", "internal"}:
            multiplier *= 0.3
        if area == "architecture-and-modules" and parsed.name in {"cli.py", "__main__.py"}:
            parts = parsed.parts[1:] if parsed.parts and parsed.parts[0] == "src" else parsed.parts
            package = parts[0] if parts else ""
            imports = set(data.get("imports", []))
            if (
                len(parts) >= 2
                and package in imports
                and any(module.startswith(package + ".") for module in imports)
            ):
                multiplier *= 0.3
        if (
            area in {"architecture-and-modules", "tools-and-integrations"}
            and native_types
            and name_tokens & {"exception", "error"}
            and not (
                _tokens(" ".join(public_callables))
                & {"handle", "dispatch", "request", "connect", "send", "receive", "run"}
            )
        ):
            multiplier *= 0.3
        if category == "docs" and area != "project-purpose":
            multiplier *= 0.1
        if category == "critical_config" and area != "configuration-and-deployment":
            multiplier *= 0.3
        # Prefer the public module boundary over repeated names deep in fixtures
        # or implementation trees, without excluding any candidate.
        depth_divisor = 1.0 + 0.15 * max(0, len(parsed.parts) - 2)
        if "executable-integration-boundary" in reasons:
            # A concrete I/O implementation is a boundary even when its
            # build root or language namespace adds physical directories.
            depth_divisor = 1.0
        relevance[path] = {
            "name_matches": sorted(name_matches),
            "directory_matches": sorted(directory_matches),
            "definition_matches": sorted(definition_matches),
            "word_score": word_score,
            "canonical_category": canonical_category,
            "native_callable_count": len(callables),
            "public_stages": sorted(public_stages),
            "role_bonus": role_bonus,
            "role_reasons": reasons,
            "prior_multiplier": multiplier,
            "depth_divisor": depth_divisor,
            "score": (word_score + role_bonus) * multiplier / depth_divisor,
        }
    return relevance


def blend_area_scores(
    files: dict[str, dict],
    structural: dict[str, float],
    area: str,
    *,
    seeds: set[str],
    weight: float,
) -> dict[str, float]:
    if not 0 <= weight <= 1:
        raise ValueError("relevance weight must be between zero and one")
    if not files or weight == 0:
        return dict(structural)
    details = explain_area_relevance(files, area, seeds)
    relevance = {path: detail["score"] for path, detail in details.items()}
    relevance_max = max(relevance.values(), default=0.0)
    if relevance_max == 0:
        return dict(structural)
    structural_max = max(structural.values(), default=0.0) or 1.0
    combined = {
        path: (1 - weight)
        * structural.get(path, 0.0)
        / structural_max
        * details[path]["prior_multiplier"]
        + weight * relevance[path] / relevance_max
        for path in sorted(files)
    }
    total = math.fsum(combined.values())
    return {path: value / total for path, value in combined.items()}
