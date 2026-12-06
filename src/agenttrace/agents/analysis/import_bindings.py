"""Static local import bindings, using language parsers without executing source."""

from __future__ import annotations

import ast
import posixpath
from pathlib import PurePosixPath
from typing import NotRequired, TypedDict

from tree_sitter import Node, Parser

from agenttrace.agents.analysis.symbol_extractor import LANGUAGE_MAP


class ImportBinding(TypedDict):
    module: str
    name: str
    calls: NotRequired[int]


def extract_import_bindings(path: str, content: str) -> dict[str, ImportBinding]:
    if path.endswith(".py"):
        return _python_bindings(content)
    ext = PurePosixPath(path).suffix
    language = LANGUAGE_MAP.get(ext)
    if language is None:
        return {}
    root = Parser(language).parse(content.encode("utf-8")).root_node
    bindings: dict[str, ImportBinding] = {}
    for node in root.named_children:
        if ext in {".ts", ".tsx", ".js", ".jsx"}:
            source = node.child_by_field_name("source")
            if node.type not in {"import_statement", "export_statement"} or source is None:
                continue
            module = _text(source)[1:-1]
            # Also preserve side-effect-only module dependencies.
            bindings[f"@module:{module}"] = {"module": module, "name": ""}
            for child in _walk(node):
                if child.type in {"import_specifier", "export_specifier"}:
                    name = _text(child.child_by_field_name("name"))
                    alias = _text(child.child_by_field_name("alias")) or name
                    bindings[alias] = {"module": module, "name": name}
                elif child.type == "namespace_import":
                    bindings[_text(child.named_children[0])] = {"module": module, "name": ""}
                elif child.type == "import_clause":
                    for item in child.named_children:
                        if item.type == "identifier":
                            bindings[_text(item)] = {"module": module, "name": "default"}
        elif ext == ".rs":
            if node.type == "use_declaration":
                argument = node.child_by_field_name("argument")
                if argument is not None:
                    _rust_use(argument, "", bindings)
            elif node.type == "mod_item" and node.child_by_field_name("body") is None:
                name = _text(node.child_by_field_name("name"))
                bindings[name] = {"module": f"self::{name}", "name": ""}
    if ext in {".ts", ".tsx", ".js", ".jsx"}:
        _commonjs_bindings(root, bindings)
        for node in _walk(root):
            if node.type != "call_expression":
                continue
            function = node.child_by_field_name("function")
            if function is None or function.type != "member_expression":
                continue
            receiver = _text(function.child_by_field_name("object"))
            name = _text(function.child_by_field_name("property"))
            _record_call(bindings, receiver, name)
    return bindings


def _commonjs_bindings(root: Node, bindings: dict[str, ImportBinding]) -> None:
    statements = [node.child_by_field_name("declaration") or node for node in root.named_children]
    declarations = [
        child
        for statement in statements
        if statement.type in {"lexical_declaration", "variable_declaration"}
        for child in statement.named_children
        if child.type == "variable_declarator"
    ]
    if "require" in bindings or any(
        "require" in _pattern_bindings(node.child_by_field_name("name"))
        for node in [*declarations, *statements]
    ):
        return
    for statement in statements:
        if statement.type in {"lexical_declaration", "variable_declaration"}:
            for declaration in statement.named_children:
                if declaration.type != "variable_declarator":
                    continue
                target = declaration.child_by_field_name("name")
                value = declaration.child_by_field_name("value")
                imported_name = ""
                if value is not None and value.type == "member_expression":
                    imported_name = _text(value.child_by_field_name("property"))
                    value = value.child_by_field_name("object")
                module = _literal_require(value)
                if module is None or target is None:
                    continue
                bindings[f"@module:{module}"] = {"module": module, "name": ""}
                for alias, name in _pattern_bindings(target, imported_name).items():
                    bindings[alias] = {"module": module, "name": name}
        elif statement.type == "expression_statement" and statement.named_children:
            value = statement.named_children[0]
            if value.type == "assignment_expression":
                if not _text(value.child_by_field_name("left")).startswith(
                    ("module.exports", "exports.")
                ):
                    continue
                value = value.child_by_field_name("right")
            module = _literal_require(value)
            if module is not None:
                bindings[f"@module:{module}"] = {"module": module, "name": ""}


def _pattern_bindings(node: Node | None, prefix: str = "") -> dict[str, str]:
    """Bind pattern targets, never keys or default-value expressions."""
    if node is None:
        return {}
    if node.type == "identifier":
        return {_text(node): prefix}
    if node.type == "shorthand_property_identifier_pattern":
        name = _text(node)
        return {name: f"{prefix}.{name}" if prefix else name}
    if node.type in {"assignment_pattern", "object_assignment_pattern"}:
        return _pattern_bindings(node.child_by_field_name("left"), prefix)
    if node.type == "pair_pattern":
        key = _text(node.child_by_field_name("key"))
        return _pattern_bindings(
            node.child_by_field_name("value"), f"{prefix}.{key}" if prefix else key
        )
    result = {}
    if node.type in {"object_pattern", "array_pattern", "rest_pattern"}:
        for child in node.named_children:
            result.update(_pattern_bindings(child, prefix))
    return result


def _literal_require(node: Node | None) -> str | None:
    if node is None or node.type != "call_expression":
        return None
    if _text(node.child_by_field_name("function")) != "require":
        return None
    arguments = node.child_by_field_name("arguments")
    if arguments is None or len(arguments.named_children) != 1:
        return None
    argument = arguments.named_children[0]
    if argument.type != "string" or "\\" in _text(argument):
        return None
    return _text(argument)[1:-1]


def _python_bindings(content: str) -> dict[str, ImportBinding]:
    try:
        tree = ast.parse(content)
    except (SyntaxError, ValueError):
        return {}
    bindings: dict[str, ImportBinding] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            for name in node.names:
                bindings[name.asname or name.name] = {"module": module, "name": name.name}
        elif isinstance(node, ast.Import):
            for name in node.names:
                bindings[f"@module:{name.name}"] = {"module": name.name, "name": ""}
                alias = name.asname or name.name.split(".")[0]
                module = name.name if name.asname else alias
                bindings[alias] = {"module": module, "name": ""}
    # Query call tags contain the member name; constrain qualified module calls
    # to their import rather than matching a same-named function elsewhere.
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            _record_call(bindings, ast.unparse(node.func.value), node.func.attr)
    return bindings


def _record_call(bindings: dict[str, ImportBinding], receiver: str, name: str) -> None:
    root, _, suffix = receiver.partition(".")
    binding = bindings.get(root)
    if binding is None:
        return
    module = binding["module"]
    for component in (binding["name"], suffix):
        if component:
            module += ("" if module.endswith(".") else ".") + component
    key = f"@call:{receiver}.{name}"
    previous = bindings.get(key)
    bindings[key] = {
        "module": module,
        "name": name,
        "calls": previous.get("calls", 0) + 1 if previous else 1,
    }


def _walk(node: Node):
    yield node
    for child in node.named_children:
        yield from _walk(child)


def _text(node: Node | None) -> str:
    return node.text.decode("utf-8") if node is not None and node.text is not None else ""


def _rust_use(node: Node, prefix: str, bindings: dict[str, ImportBinding]) -> None:
    if node.type == "scoped_use_list":
        path = _text(node.child_by_field_name("path"))
        listing = node.child_by_field_name("list")
        if listing is not None:
            _rust_use(listing, f"{prefix}{path}::", bindings)
    elif node.type == "use_list":
        for child in node.named_children:
            _rust_use(child, prefix, bindings)
    else:
        if node.type == "use_as_clause":
            path = prefix + _text(node.child_by_field_name("path"))
            alias = _text(node.child_by_field_name("alias"))
        else:
            path = prefix + _text(node)
            alias = path.rsplit("::", 1)[-1]
        module, _, name = path.rpartition("::")
        if module and name and name != "*":
            bindings[alias] = {"module": module, "name": name}


def resolve_module(source: str, module: str, available: set[str]) -> str | None:
    directory = posixpath.dirname(source)
    if source.endswith(".py"):
        levels = len(module) - len(module.lstrip("."))
        suffix = module[levels:].replace(".", "/")
        if levels:
            root = directory
            for _ in range(levels - 1):
                root = posixpath.dirname(root)
            bases = [posixpath.join(root, suffix)]
        else:
            bases = [suffix, posixpath.join("src", suffix)]
        extensions, indices = (".py",), ("__init__.py",)
    elif source.endswith(".rs"):
        parts = module.split("::")
        logical = directory
        if PurePosixPath(source).name not in {"main.rs", "lib.rs", "mod.rs"}:
            logical = posixpath.join(directory, PurePosixPath(source).stem)
        if parts[0] == "crate":
            prefix, marker, _ = source.rpartition("src/")
            root = prefix + marker.rstrip("/") if marker else directory
            parts = parts[1:]
        else:
            root = logical
            while parts and parts[0] in {"self", "super"}:
                if parts.pop(0) == "super":
                    root = posixpath.dirname(root)
        bases = [posixpath.join(root, *parts)]
        extensions, indices = (".rs",), ("mod.rs",)
    else:
        if not module.startswith("."):
            return None
        bases = [posixpath.join(directory, module)]
        extensions = (".ts", ".tsx", ".js", ".jsx")
        indices = ("index.ts", "index.tsx", "index.js", "index.jsx")
    for base in bases:
        base = posixpath.normpath(base)
        candidates = [base, *(base + ext for ext in extensions)]
        candidates.extend(posixpath.join(base, index) for index in indices)
        for candidate in candidates:
            if candidate in available:
                return candidate
    return None
