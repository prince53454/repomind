"""AST parsing utilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .languages import get_parser
from .types import SourceRange


def parse_source(language: str, source: bytes | str) -> tuple[Any, bool, list[SourceRange]]:
    """Parse source code. Returns (tree, has_errors, error_ranges)."""
    if isinstance(source, str):
        source = source.encode("utf-8")
    loaded = get_parser(language)
    tree = loaded.parser.parse(source)
    has_errors = tree.root_node.has_error
    error_ranges: list[SourceRange] = []
    _collect_errors(tree.root_node, error_ranges)
    return tree, has_errors, error_ranges


def incremental_parse(
    language: str,
    new_source: bytes | str,
    old_tree: Any,
    old_source: bytes | str,
) -> tuple[Any, bool, list[SourceRange]]:
    """Incrementally re-parse source given the previous tree and source."""
    if isinstance(new_source, str):
        new_source = new_source.encode("utf-8")
    if isinstance(old_source, str):
        old_source = old_source.encode("utf-8")
    loaded = get_parser(language)
    tree = loaded.parser.parse(new_source, old_tree=old_tree)
    has_errors = tree.root_node.has_error
    error_ranges: list[SourceRange] = []
    _collect_errors(tree.root_node, error_ranges)
    return tree, has_errors, error_ranges


def parse_file(path: str | Path) -> tuple[str, Any, bool, list[SourceRange]] | None:
    """Detect language, read file, parse. Returns None if unsupported."""
    language = detect_language_safe(str(path))
    if language is None:
        return None
    try:
        source = Path(path).read_bytes()
    except OSError:
        return None
    tree, has_errors, error_ranges = parse_source(language, source)
    return language, tree, has_errors, error_ranges


def detect_language_safe(path: str) -> str | None:
    from .languages import detect_language

    return detect_language(path)


def _collect_errors(node: Any, out: list[SourceRange]) -> None:
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current.type == "ERROR" or current.is_missing:
            out.append(
                SourceRange(
                    start_line=current.start_point[0] + 1,
                    start_column=current.start_point[1],
                    end_line=current.end_point[0] + 1,
                    end_column=current.end_point[1],
                )
            )
        stack.extend(reversed(current.children))


def node_text(node: Any, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def node_range(node: Any) -> SourceRange:
    return SourceRange(
        start_line=node.start_point[0] + 1,
        start_column=node.start_point[1],
        end_line=node.end_point[0] + 1,
        end_column=node.end_point[1],
    )
