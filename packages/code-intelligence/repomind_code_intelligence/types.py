"""Core data types for the RepoMind code intelligence engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceRange:
    start_line: int
    start_column: int
    end_line: int
    end_column: int


@dataclass
class Symbol:
    name: str
    qualified_name: str
    kind: str
    language: str
    file_path: str
    range: SourceRange
    signature: str | None = None
    docstring: str | None = None
    parent: str | None = None
    exported: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ImportStatement:
    module: str
    names: list[str] = field(default_factory=list)
    alias: str | None = None
    range: SourceRange | None = None
    is_relative: bool = False


@dataclass
class ExportStatement:
    name: str
    kind: str
    range: SourceRange | None = None


@dataclass
class CallRelation:
    caller: str
    callee: str
    range: SourceRange
    resolved: bool = False


@dataclass
class Variable:
    name: str
    kind: str = "variable"
    range: SourceRange | None = None
    type_annotation: str | None = None


@dataclass
class ParseResult:
    file_path: str
    language: str
    parser_version: str
    symbols: list[Symbol] = field(default_factory=list)
    imports: list[ImportStatement] = field(default_factory=list)
    exports: list[ExportStatement] = field(default_factory=list)
    calls: list[CallRelation] = field(default_factory=list)
    variables: list[Variable] = field(default_factory=list)
    has_syntax_errors: bool = False
    error_ranges: list[SourceRange] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SymbolIndex:
    symbols: dict[str, list[Symbol]] = field(default_factory=dict)
    by_file: dict[str, list[Symbol]] = field(default_factory=dict)
    calls: list[CallRelation] = field(default_factory=list)
    imports: dict[str, list[ImportStatement]] = field(default_factory=dict)

    def add(self, result: ParseResult) -> None:
        self.by_file[result.file_path] = result.symbols
        for symbol in result.symbols:
            self.symbols.setdefault(symbol.qualified_name, []).append(symbol)
        self.calls.extend(result.calls)
        self.imports[result.file_path] = result.imports

    def find(self, name: str) -> list[Symbol]:
        return self.symbols.get(name, [])

    def resolve_call(self, call: CallRelation) -> Symbol | None:
        candidates = self.find(call.callee)
        if len(candidates) == 1:
            call.resolved = True
            return candidates[0]
        return None
