"""Language-aware symbol and relationship extraction."""

from __future__ import annotations

from typing import Any

from .languages import detect_language
from .parser import node_range, node_text, parse_source
from .types import (
    CallRelation,
    ExportStatement,
    ImportStatement,
    ParseResult,
    Symbol,
    Variable,
)


def extract_file(path: str, source: str | bytes) -> ParseResult | None:
    language = detect_language(path)
    if language is None:
        return None
    source_bytes = source.encode("utf-8") if isinstance(source, str) else source
    tree, has_errors, error_ranges = parse_source(language, source_bytes)
    extractor = _EXTRACTORS.get(language, _generic_extract)
    result = extractor(path, language, source_bytes, tree)
    result.has_syntax_errors = has_errors
    result.error_ranges = error_ranges
    result.parser_version = _parser_version(language)
    return result


def _parser_version(language: str) -> str:
    from .languages import PARSER_VERSIONS

    return PARSER_VERSIONS.get(language, "unknown")


def _generic_extract(path: str, language: str, source: bytes, tree: Any) -> ParseResult:
    return ParseResult(file_path=path, language=language, parser_version="")


# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------


def _extract_python(path: str, language: str, source: bytes, tree: Any) -> ParseResult:
    result = ParseResult(file_path=path, language=language, parser_version="")
    root = tree.root_node
    _walk_python(root, source, result, parent=None, exported=True)
    return result


def _walk_python(
    node: Any, source: bytes, result: ParseResult, parent: str | None, exported: bool
) -> None:
    stack: list[tuple[Any, str | None, bool]] = [(node, parent, exported)]
    while stack:
        node, parent, exported = stack.pop()
        if node.type == "function_definition":
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "<anonymous>"
            params_node = node.child_by_field_name("parameters")
            signature = f"def {name}{node_text(params_node, source) if params_node else '()'}"
            docstring = _python_docstring(node, source)
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="method" if parent else "function",
                    language="python",
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    docstring=docstring,
                    parent=parent,
                    exported=exported,
                )
            )
            # calls
            _collect_calls_python(node, source, result, qname)
            # walk body for nested definitions
            body = node.child_by_field_name("body")
            if body:
                for child in reversed(body.children):
                    stack.append((child, qname, exported))
            continue
        if node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "<anonymous>"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            docstring = _python_docstring(node, source)
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="class",
                    language="python",
                    file_path=result.file_path,
                    range=rng,
                    docstring=docstring,
                    parent=parent,
                    exported=exported,
                )
            )
            body = node.child_by_field_name("body")
            if body:
                for child in reversed(body.children):
                    stack.append((child, qname, exported))
            continue
        if node.type in {"import_statement", "import_from_statement"}:
            imp = _parse_python_import(node, source)
            if imp:
                result.imports.append(imp)
            continue
        if node.type == "assignment":
            # variable capture (top-level or in class)
            left = node.child_by_field_name("left")
            if left and left.type == "identifier":
                name = node_text(left, source)
                result.variables.append(Variable(name=name, range=node_range(node)))
            continue
        for child in reversed(node.children):
            stack.append((child, parent, exported))


def _python_docstring(node: Any, source: bytes) -> str | None:
    body = node.child_by_field_name("body")
    if body is None:
        return None
    for child in body.children:
        if child.type == "expression_statement":
            # first expression statement may be string
            for c in child.children:
                if c.type in {"string", "concatenated_string"}:
                    text = node_text(c, source)
                    return _strip_quotes(text)
        break
    return None


def _strip_quotes(text: str) -> str:
    text = text.strip()
    for q in ('"""', "'''", '"', "'"):
        if text.startswith(q) and text.endswith(q) and len(text) >= 2 * len(q):
            return (
                text[len(q) : -len(q) if len(q) > 1 else None].strip()
                if len(q) == 1
                else text[len(q) : -len(q)].strip()
            )
    return text


def _parse_python_import(node: Any, source: bytes) -> ImportStatement | None:
    node_text(node, source)
    rng = node_range(node)
    if node.type == "import_statement":
        # import x, y
        names = []
        # children identifiers after import
        for child in node.children:
            if child.type == "dotted_name":
                names.append(node_text(child, source))
            elif child.type == "aliased_import":
                name_node = child.child_by_field_name("name")
                if name_node:
                    names.append(node_text(name_node, source))
        return ImportStatement(module="", names=names, range=rng)
    if node.type == "import_from_statement":
        module_node = node.child_by_field_name("module_name")
        module = node_text(module_node, source) if module_node else ""
        names = []
        for child in node.children:
            if child.type == "dotted_name" and child != module_node:
                names.append(node_text(child, source))
            elif child.type == "import_list":
                for n in child.children:
                    if n.type in {"identifier", "dotted_name", "aliased_import"}:
                        if n.type == "aliased_import":
                            nn = n.child_by_field_name("name")
                            if nn:
                                names.append(node_text(nn, source))
                        else:
                            names.append(node_text(n, source))
        relative = module.startswith(".")
        return ImportStatement(module=module, names=names, range=rng, is_relative=relative)
    return None


def _collect_calls_python(node: Any, source: bytes, result: ParseResult, caller: str) -> None:
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current.type == "call":
            func_node = current.child_by_field_name("function")
            if func_node:
                callee = node_text(func_node, source)
                # simplify: last identifier
                if "." in callee:
                    callee = callee.split(".")[-1]
                result.calls.append(
                    CallRelation(caller=caller, callee=callee, range=node_range(current))
                )
        stack.extend(reversed(current.children))


# ---------------------------------------------------------------------------
# JavaScript / TypeScript
# ---------------------------------------------------------------------------


def _extract_js(path: str, language: str, source: bytes, tree: Any) -> ParseResult:
    result = ParseResult(file_path=path, language=language, parser_version="")
    _walk_js(tree.root_node, source, result, parent=None)
    return result


def _walk_js(node: Any, source: bytes, result: ParseResult, parent: str | None) -> None:
    stack: list[tuple[Any, str | None]] = [(node, parent)]
    while stack:
        node, parent = stack.pop()
        ntype = node.type
        if ntype in {"function_declaration", "function"}:
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            params_node = node.child_by_field_name("parameters")
            signature = f"function {name}{node_text(params_node, source) if params_node else '()'}"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="function",
                    language=result.language,
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    parent=parent,
                )
            )
            _collect_calls_js(node, source, result, qname)
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype in {"class_declaration", "class"}:
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="class",
                    language=result.language,
                    file_path=result.file_path,
                    range=rng,
                    parent=parent,
                )
            )
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype == "method_definition":
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            params_node = node.child_by_field_name("parameters")
            signature = f"{name}{node_text(params_node, source) if params_node else '()'}"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="method",
                    language=result.language,
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    parent=parent,
                )
            )
            _collect_calls_js(node, source, result, qname)
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype == "import_statement":
            _parse_js_import(node, source, result)
            continue
        if ntype == "export_statement":
            _parse_js_export(node, source, result)
            for child in reversed(node.children):
                stack.append((child, parent))
            continue
        if ntype in {"variable_declaration", "lexical_declaration"}:
            for child in node.children:
                if child.type == "variable_declarator":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        name = node_text(name_node, source)
                        result.variables.append(Variable(name=name, range=node_range(child)))
            continue
        for child in reversed(node.children):
            stack.append((child, parent))


def _parse_js_import(node: Any, source: bytes, result: ParseResult) -> None:
    # import x from 'mod'  or import {a,b} from 'mod'
    module = ""
    names: list[str] = []
    for child in node.children:
        if child.type == "string":
            module = node_text(child, source).strip("'\"`")
        elif child.type == "import_clause":
            for c in child.children:
                if c.type == "identifier":
                    names.append(node_text(c, source))
                elif c.type == "named_imports":
                    for n in c.children:
                        if n.type == "import_specifier":
                            id_node = n.child_by_field_name("name")
                            if id_node:
                                names.append(node_text(id_node, source))
    result.imports.append(ImportStatement(module=module, names=names, range=node_range(node)))


def _parse_js_export(node: Any, source: bytes, result: ParseResult) -> None:
    for child in node.children:
        if child.type in {"function_declaration", "class_declaration"}:
            name_node = child.child_by_field_name("name")
            if name_node:
                result.exports.append(
                    ExportStatement(
                        name=node_text(name_node, source), kind=child.type, range=node_range(node)
                    )
                )
        if child.type == "export_clause":
            for spec in child.children:
                if spec.type == "export_specifier":
                    name_node = spec.child_by_field_name("name")
                    if name_node:
                        result.exports.append(
                            ExportStatement(
                                name=node_text(name_node, source),
                                kind="named",
                                range=node_range(node),
                            )
                        )


def _collect_calls_js(node: Any, source: bytes, result: ParseResult, caller: str) -> None:
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current.type == "call_expression":
            func_node = current.child_by_field_name("function")
            if func_node:
                callee = node_text(func_node, source)
                if "." in callee:
                    callee = callee.split(".")[-1]
                result.calls.append(
                    CallRelation(caller=caller, callee=callee, range=node_range(current))
                )
        stack.extend(reversed(current.children))


# ---------------------------------------------------------------------------
# Java
# ---------------------------------------------------------------------------


def _extract_java(path: str, language: str, source: bytes, tree: Any) -> ParseResult:
    result = ParseResult(file_path=path, language=language, parser_version="")
    _walk_java(tree.root_node, source, result, parent=None)
    return result


def _walk_java(node: Any, source: bytes, result: ParseResult, parent: str | None) -> None:
    stack: list[tuple[Any, str | None]] = [(node, parent)]
    while stack:
        node, parent = stack.pop()
        ntype = node.type
        if ntype == "class_declaration":
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="class",
                    language="java",
                    file_path=result.file_path,
                    range=rng,
                    parent=parent,
                )
            )
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype in {"method_declaration", "constructor_declaration"}:
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            params_node = node.child_by_field_name("parameters")
            signature = f"{name}{node_text(params_node, source) if params_node else '()'}"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="method",
                    language="java",
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    parent=parent,
                )
            )
            _collect_calls_java(node, source, result, qname)
            continue
        if ntype == "import_declaration":
            # import a.b.C;
            text = node_text(node, source).strip().rstrip(";").replace("import ", "", 1).strip()
            static = text.startswith("static ")
            if static:
                text = text[len("static ") :]
            result.imports.append(ImportStatement(module=text, range=node_range(node)))
            continue
        if ntype == "field_declaration":
            for child in node.children:
                if child.type == "variable_declarator":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        result.variables.append(
                            Variable(name=node_text(name_node, source), range=node_range(child))
                        )
            continue
        for child in reversed(node.children):
            stack.append((child, parent))


def _collect_calls_java(node: Any, source: bytes, result: ParseResult, caller: str) -> None:
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current.type == "method_invocation":
            name_node = current.child_by_field_name("name")
            if name_node:
                result.calls.append(
                    CallRelation(
                        caller=caller,
                        callee=node_text(name_node, source),
                        range=node_range(current),
                    )
                )
        stack.extend(reversed(current.children))


# ---------------------------------------------------------------------------
# Go
# ---------------------------------------------------------------------------


def _extract_go(path: str, language: str, source: bytes, tree: Any) -> ParseResult:
    result = ParseResult(file_path=path, language=language, parser_version="")
    _walk_go(tree.root_node, source, result, parent=None)
    return result


def _walk_go(node: Any, source: bytes, result: ParseResult, parent: str | None) -> None:
    stack: list[tuple[Any, str | None]] = [(node, parent)]
    while stack:
        node, parent = stack.pop()
        ntype = node.type
        if ntype == "function_declaration":
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            params_node = node.child_by_field_name("parameters")
            signature = f"func {name}{node_text(params_node, source) if params_node else '()'}"
            rng = node_range(node)
            qname = name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="function",
                    language="go",
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    parent=parent,
                )
            )
            _collect_calls_go(node, source, result, qname)
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype == "method_declaration":
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            params_node = node.child_by_field_name("parameters")
            signature = f"func {name}{node_text(params_node, source) if params_node else '()'}"
            receiver = node.child_by_field_name("receiver")
            parent_name = None
            if receiver:
                # (r *Type)
                rtext = node_text(receiver, source)
                m = rtext.strip("() ").split()[-1].lstrip("*")
                parent_name = m
            rng = node_range(node)
            qname = f"{parent_name}.{name}" if parent_name else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="method",
                    language="go",
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    parent=parent_name,
                )
            )
            _collect_calls_go(node, source, result, qname)
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype == "type_declaration":
            for spec in node.children:
                if spec.type == "type_spec":
                    name_node = spec.child_by_field_name("name")
                    if name_node:
                        name = node_text(name_node, source)
                        rng = node_range(spec)
                        result.symbols.append(
                            Symbol(
                                name=name,
                                qualified_name=name,
                                kind="type",
                                language="go",
                                file_path=result.file_path,
                                range=rng,
                                parent=parent,
                            )
                        )
            continue
        if ntype == "import_declaration":
            # import ( ... ) or import "x"
            for child in node.children:
                if child.type == "import_spec":
                    path_node = child.child_by_field_name("path")
                    if path_node:
                        mod = node_text(path_node, source).strip('"')
                        result.imports.append(ImportStatement(module=mod, range=node_range(child)))
                elif child.type == "import_spec_list":
                    for spec in child.children:
                        if spec.type == "import_spec":
                            path_node = spec.child_by_field_name("path")
                            if path_node:
                                mod = node_text(path_node, source).strip('"')
                                result.imports.append(
                                    ImportStatement(module=mod, range=node_range(spec))
                                )
            # single import
            if node.child_by_field_name("path"):
                path_node = node.child_by_field_name("path")
                mod = node_text(path_node, source).strip('"')
                result.imports.append(ImportStatement(module=mod, range=node_range(node)))
            continue
        if ntype in {"var_declaration", "const_declaration"}:
            for child in node.children:
                if child.type == "var_spec" or child.type == "const_spec":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        result.variables.append(
                            Variable(name=node_text(name_node, source), range=node_range(child))
                        )
            continue
        for child in reversed(node.children):
            stack.append((child, parent))


def _collect_calls_go(node: Any, source: bytes, result: ParseResult, caller: str) -> None:
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current.type == "call_expression":
            func_node = current.child_by_field_name("function")
            if func_node:
                callee = node_text(func_node, source)
                if "." in callee:
                    callee = callee.split(".")[-1]
                result.calls.append(
                    CallRelation(caller=caller, callee=callee, range=node_range(current))
                )
        stack.extend(reversed(current.children))


# ---------------------------------------------------------------------------
# C++
# ---------------------------------------------------------------------------


def _extract_cpp(path: str, language: str, source: bytes, tree: Any) -> ParseResult:
    result = ParseResult(file_path=path, language=language, parser_version="")
    _walk_cpp(tree.root_node, source, result, parent=None)
    return result


def _walk_cpp(node: Any, source: bytes, result: ParseResult, parent: str | None) -> None:
    stack: list[tuple[Any, str | None]] = [(node, parent)]
    while stack:
        node, parent = stack.pop()
        ntype = node.type
        if ntype in {"class_specifier", "struct_specifier"}:
            name_node = node.child_by_field_name("name")
            name = node_text(name_node, source) if name_node else "anonymous"
            rng = node_range(node)
            qname = f"{parent}.{name}" if parent else name
            result.symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind="class" if ntype == "class_specifier" else "struct",
                    language="cpp",
                    file_path=result.file_path,
                    range=rng,
                    parent=parent,
                )
            )
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype == "function_definition":
            decl = node.child_by_field_name("declarator")
            func_name: str | None = None
            if decl:
                # declarator may be function_declarator
                if decl.type == "function_declarator":
                    name_node = decl.child_by_field_name("declarator")
                    if name_node:
                        func_name = node_text(name_node, source)
                elif decl.type == "identifier":
                    func_name = node_text(decl, source)
            if func_name is None:
                func_name = "anonymous"
            params_node = None
            if decl and decl.type == "function_declarator":
                params_node = decl.child_by_field_name("parameters")
            signature = f"{func_name}{node_text(params_node, source) if params_node else '()'}"
            rng = node_range(node)
            qname = f"{parent}.{func_name}" if parent else func_name
            result.symbols.append(
                Symbol(
                    name=func_name,
                    qualified_name=qname,
                    kind="function",
                    language="cpp",
                    file_path=result.file_path,
                    range=rng,
                    signature=signature,
                    parent=parent,
                )
            )
            _collect_calls_cpp(node, source, result, qname)
            body = node.child_by_field_name("body")
            if body:
                for c in reversed(body.children):
                    stack.append((c, qname))
            continue
        if ntype == "declaration":
            # #include handled separately; variable declarations
            for child in node.children:
                if child.type == "init_declarator":
                    name_node = child.child_by_field_name("declarator")
                    if name_node and name_node.type == "identifier":
                        result.variables.append(
                            Variable(name=node_text(name_node, source), range=node_range(child))
                        )
            continue
        if ntype == "preproc_include":
            # treat as import
            text = node_text(node, source).strip()
            result.imports.append(ImportStatement(module=text, range=node_range(node)))
            continue
        for child in reversed(node.children):
            stack.append((child, parent))


def _collect_calls_cpp(node: Any, source: bytes, result: ParseResult, caller: str) -> None:
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current.type == "call_expression":
            func_node = current.child_by_field_name("function")
            if func_node:
                callee = node_text(func_node, source)
                if "." in callee:
                    callee = callee.split(".")[-1]
                result.calls.append(
                    CallRelation(caller=caller, callee=callee, range=node_range(current))
                )
        stack.extend(reversed(current.children))


_EXTRACTORS = {
    "python": _extract_python,
    "javascript": _extract_js,
    "typescript": _extract_js,
    "tsx": _extract_js,
    "java": _extract_java,
    "go": _extract_go,
    "cpp": _extract_cpp,
    "c": _extract_cpp,
}
