"""Symbol index builder for RepoMind code intelligence."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from .extractors import extract_file
from .types import SymbolIndex


def build_index(files: Iterable[tuple[str, str | bytes]]) -> SymbolIndex:
    """Build a symbol index from an iterable of (path, source) pairs."""
    index = SymbolIndex()
    for path, source in files:
        result = extract_file(path, source)
        if result is not None:
            index.add(result)
    # Cross-file resolution: mark calls resolved if a unique symbol matches.
    for call in index.calls:
        index.resolve_call(call)
    return index


def build_index_from_directory(root: str | Path) -> SymbolIndex:
    from .languages import detect_language

    pairs = []
    for path in Path(root).rglob("*"):
        if path.is_file() and detect_language(path) is not None:
            try:
                pairs.append((str(path), path.read_bytes()))
            except OSError:
                continue
    return build_index(pairs)
