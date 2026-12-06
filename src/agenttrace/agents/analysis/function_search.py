"""Retrieve implemented callables and return source at their declaration boundaries."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from agenttrace.agents.analysis import symbol_extractor as tags
from agenttrace.agents.analysis.file_search import (
    SearchDocument,
    _vocabulary,
    rank_implementation_files,
)

if TYPE_CHECKING:
    from tree_sitter import Node


@dataclass
class IndexedFunction:
    path: str
    first: int
    last: int
    document: SearchDocument


@lru_cache(maxsize=16)
def _function_query(extension: str):
    if tags.Query is None:
        return None
    return tags.Query(tags.LANGUAGE_MAP[extension], tags._load_query(extension))


def _comment_start(declaration: Node) -> int:
    start = declaration.start_byte
    current = declaration
    while current.parent and current.parent.type in {
        "decorated_definition",
        "export_statement",
        "lexical_declaration",
        "variable_declaration",
    }:
        current = current.parent
    previous = current.prev_named_sibling
    while (
        previous
        and "comment" in previous.type
        and current.start_point.row - previous.end_point.row <= 1
    ):
        start = previous.start_byte
        current = previous
        previous = previous.prev_named_sibling
    return start


def index_functions(path: str, source: str) -> list[IndexedFunction]:
    extension = Path(path).suffix.lower()
    language = tags.LANGUAGE_MAP.get(extension)
    if language is None or tags.Parser is None or tags.QueryCursor is None:
        return []
    query = _function_query(extension)
    if query is None:
        return []
    raw = source.encode()
    tree = tags.Parser(language).parse(raw)
    captures = tags.QueryCursor(query).captures(tree.root_node)
    results = []
    for kind in (
        "name.definition.function",
        "name.definition.method",
        "name.definition.constructor",
    ):
        for name in captures.get(kind, []):
            declaration = name.parent
            if declaration is None:
                continue
            body = declaration.child_by_field_name("body")
            value = declaration.child_by_field_name("value")
            if body is None and value is not None:
                body = value.child_by_field_name("body")
            if body is None:
                continue
            source_unit = raw[_comment_start(declaration) : declaration.end_byte].decode()
            document = SearchDocument.from_source(path, source_unit, [])
            document.path = f"{path}:{name.start_byte}"
            document.names = set(_vocabulary(raw[name.start_byte : name.end_byte].decode()))
            last = declaration.end_point.row + int(declaration.end_point.column > 0)
            results.append(IndexedFunction(path, name.start_point.row + 1, last, document))
    return results


def find_functions(question: str, functions: list[IndexedFunction]) -> list[IndexedFunction]:
    by_key = {fn.document.path: fn for fn in functions}
    keys = rank_implementation_files(question, [fn.document for fn in functions])
    return [by_key[key] for key in keys[:10]]


def function_excerpts(
    functions: list[IndexedFunction], load_source: Callable[[str], str | None]
) -> list[str]:
    sources = {
        path: (load_source(path) or "").splitlines()
        for path in dict.fromkeys(fn.path for fn in functions)
    }
    blocks = []
    for fn in functions:
        lines = sources[fn.path][fn.first - 1 : min(fn.first + 11, fn.last)]
        if lines:
            numbered = [f"{n}: {line[:160]}" for n, line in enumerate(lines, fn.first)]
            blocks.append("\n".join([fn.path, *numbered]))
    return blocks
