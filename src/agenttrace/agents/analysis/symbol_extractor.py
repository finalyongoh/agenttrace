from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from agenttrace.agents.analysis.schemas.repo_map import SymbolTag

try:
    import tree_sitter_go as tsgo
    import tree_sitter_java as tsjava
    import tree_sitter_javascript as tsjs
    import tree_sitter_python as tspython
    import tree_sitter_rust as tsrust
    import tree_sitter_typescript as tsts
    from tree_sitter import Language, Parser, Query, QueryCursor

    LANGUAGE_MAP = {
        ".py": Language(tspython.language()),
        ".ts": Language(tsts.language_typescript()),
        ".tsx": Language(tsts.language_tsx()),
        ".js": Language(tsjs.language()),
        ".jsx": Language(tsjs.language()),
        ".go": Language(tsgo.language()),
        ".java": Language(tsjava.language()),
        ".rs": Language(tsrust.language()),
    }
except Exception:
    LANGUAGE_MAP = {}
    Language = None
    Parser = None
    Query = None
    QueryCursor = None

QUERY_DIR = Path(__file__).parent / "queries"
CACHE_DIR = Path(".agenttrace.tags.cache")

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_DEF_PATTERNS = [
    re.compile(r"\b(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"\b(?:export\s+)?class\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"\b(?:export\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"\bdef\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)"),
]

_QUERY_CACHE: dict[str, str] = {}
_mtime_cache: dict[str, tuple[float, list[SymbolTag]]] = {}
_public_callable_cache: dict[str, tuple[float, list[str]]] = {}


def _content_hash(content: str) -> float:
    """content 기반 캐시 키 (mtime 대용)."""
    return float(int(hashlib.sha256(content.encode("utf-8")).hexdigest()[:16], 16))


def _load_cache(path: str, content_hash: float) -> list[SymbolTag] | None:
    """algorithm.md §6: content hash 기반 파일별 캐시."""
    cached = _mtime_cache.get(path)
    if cached and cached[0] == content_hash:
        return cached[1]
    return None


def _save_cache(
    path: str, content_hash: float, tags: list[SymbolTag], public_callables: list[str] | None = None
) -> None:
    """캐시 저장 (인메모리)."""
    _mtime_cache[path] = (content_hash, tags)
    _public_callable_cache[path] = (content_hash, public_callables or [])


def extract_public_callables(path: str, content: str) -> list[str]:
    """Native declaration visibility only; regex fallback supplies no evidence."""
    extract_symbols_tree_sitter(path, content)
    cached = _public_callable_cache.get(path)
    if cached is not None and cached[0] == _content_hash(content):
        return list(cached[1])
    return []


def _commonjs_exports(root: Any) -> set[str]:
    """Resolve only direct, top-level CommonJS export aliases."""

    def text(node: Any) -> str:
        return node.text.decode("utf-8") if node is not None else ""

    def bound_names(node: Any) -> set[str]:
        if node is None:
            return set()
        if node.type in {"identifier", "shorthand_property_identifier_pattern"}:
            return {text(node)}
        if node.type == "pair_pattern":
            return bound_names(node.child_by_field_name("value"))
        if node.type in {"assignment_pattern", "object_assignment_pattern"}:
            return bound_names(node.child_by_field_name("left"))
        if node.type in {"object_pattern", "array_pattern", "rest_pattern"}:
            return set().union(*(bound_names(child) for child in node.named_children))
        return set()

    statements = [node.child_by_field_name("declaration") or node for node in root.named_children]
    for statement in statements:
        nodes = (
            statement.named_children
            if statement.type in {"lexical_declaration", "variable_declaration"}
            else [statement]
        )
        if any(
            bound_names(node.child_by_field_name("name")) & {"module", "exports"} for node in nodes
        ):
            return set()
    names = {"exports", "module.exports"}

    def collect(node: Any) -> bool:
        if node is None or node.type != "assignment_expression":
            return False
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        nested = collect(right)
        target = text(left)
        receiver = text(left.child_by_field_name("object")) if left is not None else ""
        if (
            target in names - {"exports", "module.exports"}
            and not nested
            and text(right) not in names
        ):
            names.discard(target)
            return False
        if target in names or receiver in names:
            if right is not None and right.type == "identifier":
                names.add(text(right))
            return True
        if nested and left is not None and left.type == "identifier":
            names.add(target)
            return True
        return False

    for statement in statements:
        if statement.type in {"lexical_declaration", "variable_declaration"}:
            for node in statement.named_children:
                if node.type == "variable_declarator" and collect(
                    node.child_by_field_name("value")
                ):
                    target = node.child_by_field_name("name")
                    if target is not None and target.type == "identifier":
                        names.add(text(target))
        elif statement.type == "expression_statement" and statement.named_children:
            collect(statement.named_children[0])
    return names


def _esm_export_names(root: Any) -> set[str]:
    names = set()
    for statement in root.named_children:
        if (
            statement.type != "export_statement"
            or statement.child_by_field_name("source") is not None
        ):
            continue
        for child in statement.named_children:
            if child.type == "export_clause":
                for item in child.named_children:
                    name = item.child_by_field_name("name")
                    if name is not None:
                        names.add(name.text.decode("utf-8"))
    return names


def _python_decorator_shadowed(wrapper: Any, name: str) -> bool:
    """Reject known local rebindings of a standard decorator's root name."""

    def text(node: Any) -> str:
        return node.text.decode("utf-8") if node is not None else ""

    def binds(statement: Any) -> bool:
        if statement.type == "decorated_definition":
            statement = statement.child_by_field_name("definition")
            declared_name = statement.child_by_field_name("name")
            if (
                declared_name is not None
                and text(declared_name) == name
                and _is_python_property(declared_name)
            ):
                return False
        if statement.type in {"function_definition", "class_definition"}:
            return text(statement.child_by_field_name("name")) == name
        if statement.type in {"import_statement", "import_from_statement"}:
            module = text(statement.child_by_field_name("module_name"))
            for item in statement.children_by_field_name("name"):
                alias = item.child_by_field_name("alias")
                imported = (
                    text(item.child_by_field_name("name")) if alias is not None else text(item)
                )
                bound = text(alias) if alias is not None else imported.split(".")[0]
                if bound == name:
                    return not (
                        (module == "functools" and imported == "cached_property")
                        or (module == "builtins" and imported == "property")
                        or (not module and imported == "functools")
                    )
            return False
        if statement.type in {"assignment", "augmented_assignment", "named_expression"}:
            target = statement.child_by_field_name("left") or statement.child_by_field_name("name")
            if target is not None:
                pending = [target]
                while pending:
                    part = pending.pop()
                    if part.type == "identifier" and text(part) == name:
                        return True
                    if part.type not in {"attribute", "subscript"}:
                        pending.extend(part.named_children)
        return any(binds(child) for child in statement.named_children)

    scope = wrapper.parent
    while scope is not None:
        if scope.type in {"module", "block"}:
            if any(
                binds(item) for item in scope.named_children if item.end_byte <= wrapper.start_byte
            ):
                return True
        if scope.type == "function_definition":
            parameters = scope.child_by_field_name("parameters")
            if parameters is not None and any(
                text(item.child_by_field_name("name") or item) == name
                for item in parameters.named_children
            ):
                return True
        scope = scope.parent
    return False


def _is_python_property(node: Any) -> bool:
    declaration = node.parent
    wrapper = declaration.parent if declaration is not None else None
    if wrapper is None or wrapper.type != "decorated_definition":
        return False
    for child in wrapper.named_children:
        if child.type != "decorator":
            continue
        decorator = child.text.decode("utf-8").removeprefix("@").strip()
        if _python_decorator_shadowed(wrapper, decorator.split(".")[0]):
            continue
        if decorator in {
            "property",
            "cached_property",
            "functools.cached_property",
        } or decorator.endswith((".setter", ".deleter")):
            return True
    return False


def _is_public_callable(
    node: Any,
    ext: str,
    commonjs_exports: set[str] | None = None,
    *,
    include_properties: bool = False,
) -> bool:
    name = node.text.decode("utf-8")
    if name.startswith(("_", "#")) and not (ext == ".py" and name == "__call__"):
        return False
    declaration = node.parent
    if ext == ".py" and _is_python_property(node) and not include_properties:
        return False
    ancestors = []
    parent = declaration.parent
    while parent is not None:
        ancestors.append(parent)
        if parent.type in {
            "function_definition",
            "function_declaration",
            "function_expression",
            "arrow_function",
            "lambda",
            "function_item",
            "method_definition",
            "method_declaration",
            "constructor_declaration",
            "generator_function_declaration",
            "generator_function",
        }:
            return False
        parent = parent.parent
    if ext == ".py":
        if name == "__call__" and not any(
            parent.type == "class_definition" for parent in ancestors
        ):
            return False
        for parent in ancestors:
            if parent.type == "class_definition":
                class_name = parent.child_by_field_name("name")
                if class_name is not None and class_name.text.startswith(b"_"):
                    return False
        return True
    if ext == ".go":
        return name[0].isupper()
    if ext == ".rs":
        return any(
            child.type == "visibility_modifier" and child.text == b"pub"
            for child in declaration.children
        ) or any(
            parent.type == "trait_item"
            and any(
                child.type == "visibility_modifier" and child.text == b"pub"
                for child in parent.children
            )
            for parent in ancestors
        )
    if ext == ".java":
        if any(
            parent.type
            in {
                "class_declaration",
                "interface_declaration",
                "enum_declaration",
                "field_declaration",
            }
            and any(
                child.type == "modifiers"
                and any(token.type == "private" for token in child.children)
                for child in parent.children
            )
            for parent in ancestors
        ):
            return False
        if any(
            child.type == "modifiers" and any(token.type == "private" for token in child.children)
            for child in declaration.children
        ):
            return False
        return any(
            child.type == "modifiers" and any(token.type == "public" for token in child.children)
            for child in declaration.children
        ) or any(
            parent.type == "interface_declaration"
            and any(
                child.type == "modifiers"
                and any(token.type == "public" for token in child.children)
                for child in parent.children
            )
            for parent in ancestors
        )
    if ext in {".ts", ".tsx", ".js", ".jsx"}:
        if any(
            child.type == "accessibility_modifier" and child.text in {b"private", b"protected"}
            for child in declaration.children
        ):
            return False
        if declaration.parent.type == "export_statement":
            return True
        if (
            declaration.type == "variable_declarator"
            and declaration.parent.parent is not None
            and declaration.parent.parent.type == "export_statement"
        ):
            return True
        if commonjs_exports:
            if name in commonjs_exports:
                return True
            assignment = declaration.parent
            if assignment.type == "assignment_expression":
                left = assignment.child_by_field_name("left")
                target = left.text.decode("utf-8") if left is not None else ""
                receiver = left.child_by_field_name("object") if left is not None else None
                receiver_name = receiver.text.decode("utf-8") if receiver is not None else ""
                if (
                    target in commonjs_exports
                    or receiver_name.removesuffix(".prototype") in commonjs_exports
                ):
                    return True
        # Public methods are eligible only on an explicitly exported class.
        return any(
            parent.type == "class_declaration"
            and parent.parent is not None
            and (
                parent.parent.type == "export_statement"
                or (
                    commonjs_exports
                    and parent.child_by_field_name("name").text.decode("utf-8") in commonjs_exports
                )
            )
            for parent in ancestors
        )
    return False


_EXT_TO_QUERY_NAME = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
    ".java": "java",
    ".rs": "rust",
}


def _load_query(ext: str) -> str:
    if ext not in _QUERY_CACHE:
        query_name = _EXT_TO_QUERY_NAME.get(ext, ext[1:])
        query_path = QUERY_DIR / f"{query_name}-tags.scm"
        _QUERY_CACHE[ext] = query_path.read_text()
    return _QUERY_CACHE[ext]


def extract_symbols_tree_sitter(path: str, content: str) -> list[SymbolTag]:
    """Tree-sitter AST에서 정의/참조 태그 추출.

    algorithm.md §5.2. 미지원 언어는 regex fallback 사용.
    §6: content hash 기반 인메모리 캐시 적용.
    """
    # 캐시 확인
    ch = _content_hash(content)
    cached = _load_cache(path, ch)
    if cached is not None:
        return cached

    ext = Path(path).suffix
    language = LANGUAGE_MAP.get(ext)

    if language is None or Parser is None or Query is None or QueryCursor is None:
        result = _fallback_regex_extract(path, content)
        _save_cache(path, ch, result)
        return result

    try:
        parser = Parser(language)
        tree = parser.parse(content.encode("utf-8"))
        query_text = _load_query(ext)
        query = Query(language, query_text)
        cursor = QueryCursor(query)
        captures = cursor.captures(tree.root_node)

        commonjs_exports = (
            (_commonjs_exports(tree.root_node) | _esm_export_names(tree.root_node))
            if ext in {".js", ".jsx", ".ts", ".tsx"}
            else set()
        )

        tags: list[SymbolTag] = []
        public_callables: set[str] = set()
        callable_visibility: dict[int, bool] = {}
        for capture_name, nodes in captures.items():
            kind = "definition" if "definition" in capture_name else "reference"
            symbol_kind = capture_name.split(".")[-1]
            for node in nodes:
                node_text = node.text
                assert node_text is not None  # Tree was parsed from retained source bytes.
                name = node_text.decode("utf-8", errors="replace")
                tag_symbol_kind = symbol_kind
                public_callable = False
                if kind == "definition" and symbol_kind in {"function", "method"}:
                    declaration = node.parent
                    assert declaration is not None
                    public_callable = _is_public_callable(node, ext, commonjs_exports)
                    if ext == ".py" and _is_python_property(node):
                        tag_symbol_kind = (
                            "property"
                            if _is_public_callable(
                                node, ext, commonjs_exports, include_properties=True
                            )
                            else "private_property"
                        )
                    elif (
                        ext == ".java"
                        and declaration.type == "method_declaration"
                        and declaration.child_by_field_name("body") is None
                    ) or (ext == ".rs" and declaration.type == "function_signature_item"):
                        tag_symbol_kind = "abstract_method"
                    elif (
                        ext == ".rs"
                        and declaration.parent is not None
                        and declaration.parent.parent is not None
                        and declaration.parent.parent.type == "impl_item"
                        and declaration.parent.parent.child_by_field_name("trait") is not None
                        and declaration.parent.parent.parent is not None
                        and declaration.parent.parent.parent.type
                        in {"source_file", "declaration_list"}
                    ):
                        # Trait dispatch is concrete without a `pub` modifier on fn.
                        tag_symbol_kind = "trait_method"
                    elif not public_callable:
                        tag_symbol_kind = f"private_{symbol_kind}"
                if kind == "reference" and symbol_kind == "call" and node.parent is not None:
                    invocation = node.parent
                    receiver = invocation.child_by_field_name(
                        "object"
                    ) or invocation.child_by_field_name("operand")
                    if receiver is not None and invocation.type in {
                        "method_invocation",
                        "attribute",
                        "member_expression",
                        "selector_expression",
                    }:
                        owner = invocation.parent
                        while owner is not None:
                            if owner.type in {
                                "function_definition",
                                "function_declaration",
                                "method_declaration",
                                "method_definition",
                                "function_item",
                                "method_declaration",
                            }:
                                owner_name = owner.child_by_field_name("name")
                                if owner_name is not None:
                                    if owner.start_byte not in callable_visibility:
                                        callable_visibility[owner.start_byte] = _is_public_callable(
                                            owner_name, ext, commonjs_exports
                                        )
                                    if callable_visibility[owner.start_byte]:
                                        tag_symbol_kind = "public_member_call"
                                break
                            # An anonymous callable is a separate execution scope.
                            if owner.type in {
                                "lambda",
                                "lambda_expression",
                                "arrow_function",
                                "function_expression",
                                "generator_function",
                                "closure_expression",
                                "func_literal",
                                "constructor_declaration",
                            }:
                                break
                            owner = owner.parent
                if kind == "definition" and symbol_kind == "const":
                    parent = node.parent
                    while parent is not None:
                        if parent.type in {
                            "function_declaration",
                            "function_expression",
                            "arrow_function",
                            "method_definition",
                            "generator_function_declaration",
                            "generator_function",
                        }:
                            tag_symbol_kind = "variable"
                            break
                        parent = parent.parent
                if public_callable:
                    public_callables.add(name)
                tags.append(
                    SymbolTag(
                        file_path=path,
                        symbol_name=name,
                        symbol_kind=tag_symbol_kind,
                        line_start=node.start_point[0] + 1,
                        line_end=node.end_point[0] + 1
                        if node.end_point[0] != node.start_point[0]
                        else None,
                        tag_kind=kind,
                    )
                )

        _save_cache(path, ch, tags, sorted(public_callables))
        return tags
    except Exception:
        result = _fallback_regex_extract(path, content)
        _save_cache(path, ch, result)
        return result


def _fallback_regex_extract(path: str, content: str) -> list[SymbolTag]:
    """Tree-sitter 미지원 언어용 regex 기반 심볼 추출."""
    definitions: set[str] = set()
    for pattern in _DEF_PATTERNS:
        definitions.update(pattern.findall(content))
    references = set(_IDENT_RE.findall(content)) - definitions

    tags: list[SymbolTag] = []
    for name in sorted(definitions):
        tags.append(
            SymbolTag(
                file_path=path,
                symbol_name=name,
                symbol_kind="definition",
                line_start=0,
                tag_kind="definition",
            )
        )
    for name in sorted(references):
        tags.append(
            SymbolTag(
                file_path=path,
                symbol_name=name,
                symbol_kind="identifier",
                line_start=0,
                tag_kind="reference",
            )
        )
    return tags
