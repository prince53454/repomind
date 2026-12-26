"""Intelligent code chunking for retrieval."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from repomind_code_intelligence import extract_file


@dataclass
class CodeChunk:
    content: str
    file_path: str
    repository_id: str | None = None
    commit_sha: str | None = None
    symbol_name: str | None = None
    symbol_kind: str | None = None
    language: str | None = None
    chunk_type: str = "symbol"
    start_line: int | None = None
    end_line: int | None = None
    parent_symbol: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()


def chunk_file(
    file_path: str,
    source: str,
    repository_id: str | None = None,
    commit_sha: str | None = None,
) -> list[CodeChunk]:
    """Chunk a source file into retrieval units based on symbols."""
    chunks: list[CodeChunk] = []
    result = extract_file(file_path, source)
    lines = source.splitlines()
    if result is None:
        # fallback: whole file as one chunk
        chunks.append(
            CodeChunk(
                content=source,
                file_path=file_path,
                repository_id=repository_id,
                commit_sha=commit_sha,
                language=None,
                chunk_type="module",
                start_line=1,
                end_line=len(lines),
            )
        )
        return chunks

    language = result.language
    # symbol chunks
    for sym in result.symbols:
        start = sym.range.start_line
        end = sym.range.end_line
        if start < 1:
            start = 1
        if end > len(lines):
            end = len(lines)
        content = "\n".join(lines[start - 1 : end])
        if not content.strip():
            continue
        chunks.append(
            CodeChunk(
                content=content,
                file_path=file_path,
                repository_id=repository_id,
                commit_sha=commit_sha,
                symbol_name=sym.name,
                symbol_kind=sym.kind,
                language=language,
                chunk_type=sym.kind,
                start_line=start,
                end_line=end,
                parent_symbol=sym.parent,
            )
        )

    # Module-level chunk: keep top-level code that lives outside symbols
    # (imports, constants, module docstrings). If the file has no symbols at
    # all, index the whole file as a single module chunk.
    if not result.symbols:
        chunks.append(
            CodeChunk(
                content=source,
                file_path=file_path,
                repository_id=repository_id,
                commit_sha=commit_sha,
                language=language,
                chunk_type="module",
                start_line=1,
                end_line=len(lines),
            )
        )
        return chunks

    covered = [False] * len(lines)
    for sym in result.symbols:
        first = max(1, sym.range.start_line)
        last = min(len(lines), sym.range.end_line)
        for line_no in range(first, last + 1):
            covered[line_no - 1] = True

    uncovered = [index for index in range(len(lines)) if not covered[index]]
    if uncovered:
        runs: list[tuple[int, int]] = []
        run_start = uncovered[0]
        previous = uncovered[0]
        for index in uncovered[1:]:
            if index == previous + 1:
                previous = index
            else:
                runs.append((run_start, previous))
                run_start = index
                previous = index
        runs.append((run_start, previous))
        for start_idx, end_idx in runs:
            while start_idx <= end_idx and not lines[start_idx].strip():
                start_idx += 1
            while end_idx >= start_idx and not lines[end_idx].strip():
                end_idx -= 1
            if start_idx > end_idx:
                continue
            chunks.append(
                CodeChunk(
                    content="\n".join(lines[start_idx : end_idx + 1]),
                    file_path=file_path,
                    repository_id=repository_id,
                    commit_sha=commit_sha,
                    language=language,
                    chunk_type="module",
                    start_line=start_idx + 1,
                    end_line=end_idx + 1,
                )
            )
    return chunks


def chunk_repository(
    files: list[tuple[str, str]],
    repository_id: str | None = None,
    commit_sha: str | None = None,
) -> list[CodeChunk]:
    all_chunks: list[CodeChunk] = []
    for path, source in files:
        # Skip one pathological file instead of failing the whole repository.
        try:
            all_chunks.extend(
                chunk_file(path, source, repository_id=repository_id, commit_sha=commit_sha)
            )
        except Exception:
            continue
    return all_chunks
