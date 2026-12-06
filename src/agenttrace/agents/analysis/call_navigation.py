"""Static links from observed calls and launch settings into the local repository."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tree_sitter import Parser

from agenttrace.agents.analysis.import_bindings import (
    ImportBinding,
    extract_import_bindings,
    resolve_module,
)
from agenttrace.agents.analysis.repo_map import _resolve_bound_symbol
from agenttrace.agents.analysis.symbol_extractor import LANGUAGE_MAP


@dataclass(frozen=True)
class SourceLink:
    caller: str
    line: int
    expression: str
    path: str
    symbol: str
    definition: int


def bound_calls(
    path: str,
    source: str,
    start: int,
    files: dict[str, dict[str, Any]],
    available: set[str],
    bindings: dict[str, ImportBinding],
) -> Iterator[SourceLink]:
    language = LANGUAGE_MAP.get(Path(path).suffix)
    if not bindings or language is None:
        return
    root = Parser(language).parse(source.encode()).root_node
    pending = [root]
    resolved = {}
    while pending:
        node = pending.pop()
        pending.extend(reversed(node.named_children))
        if node.type not in {"call", "call_expression", "new_expression"}:
            continue
        callee = node.child_by_field_name("function") or node.child_by_field_name("constructor")
        if callee is None or callee.text is None:
            continue
        expression = callee.text.decode()
        key = "@call:" + expression if "." in expression else expression
        binding = bindings.get(key)
        if not binding or not binding["name"]:
            continue
        if key not in resolved:
            dest = _resolve_bound_symbol(path, binding, files, available, set())
            definitions = [
                tag["line_start"]
                for tag in (files[dest].get("symbol_tags", []) if dest else [])
                if tag["tag_kind"] == "definition" and tag["symbol_name"] == binding["name"]
            ]
            resolved[key] = (dest, definitions[0]) if dest and len(definitions) == 1 else None
        if match := resolved[key]:
            yield SourceLink(
                path,
                start + callee.start_point.row,
                expression,
                match[0],
                binding["name"],
                match[1],
            )


def navigation_links(
    files: dict[str, dict[str, Any]], windows: list[tuple[str, int, str]], readme: str = ""
) -> list[SourceLink]:
    available = set(files)
    links = []
    for match in re.finditer(r"^```(?:python|py)[ \t]*\n(.*?)^```", readme, re.M | re.S | re.I):
        example = match[1]
        for link in bound_calls(
            "example.py",
            example,
            readme.count("\n", 0, match.start(1)) + 1,
            files,
            available,
            extract_import_bindings("example.py", example),
        ):
            links.append(
                SourceLink(
                    "README", link.line, link.expression, link.path, link.symbol, link.definition
                )
            )

    calls = []
    for path, start, source in windows:
        if path in {"Makefile", "package.json", "pyproject.toml", "Dockerfile"}:
            for n, line in enumerate(source.splitlines(), start):
                if line.lstrip().startswith("#"):
                    continue
                for module, name in re.findall(r"\b([a-zA-Z_]\w*(?:\.\w+)+):([a-zA-Z_]\w*)", line):
                    dest = resolve_module("entry.py", module, available)
                    if dest:
                        links.append(SourceLink(path, n, f"{module}:{name}", dest, name, 1))
        calls.extend(
            bound_calls(
                path,
                source,
                start,
                files,
                available,
                files.get(path, {}).get("import_bindings", {}),
            )
        )
    # Prefer destinations independently referenced by multiple visible callers.
    callers: dict[str, set[str]] = {}
    for link in calls:
        callers.setdefault(link.path, set()).add(link.caller)
    links.extend(sorted(calls, key=lambda link: -len(callers[link.path])))
    return list(dict.fromkeys(links))
