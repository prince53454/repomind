"""Tests for the RepoMind code intelligence engine."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomind_code_intelligence import (
    SourceRange,
    SymbolIndex,
    build_index,
    detect_language,
    extract_file,
    parse_source,
)
from repomind_code_intelligence.languages import PARSER_VERSIONS

FIXTURES = Path(__file__).parent / "fixtures"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "filename,expected_language",
    [
        ("sample.py", "python"),
        ("sample.js", "javascript"),
        ("sample.ts", "typescript"),
        ("Sample.java", "java"),
        ("sample.go", "go"),
        ("sample.cpp", "cpp"),
    ],
)
def test_language_detection(filename: str, expected_language: str) -> None:
    assert detect_language(filename) == expected_language


def test_python_extraction() -> None:
    result = extract_file("sample.py", _read("sample.py"))
    assert result is not None
    assert result.language == "python"
    assert result.parser_version == PARSER_VERSIONS["python"]
    names = {(s.name, s.kind) for s in result.symbols}
    assert ("Animal", "class") in names
    assert ("speak", "method") in names
    assert ("greet", "function") in names
    assert ("helper", "function") in names
    # docstrings
    animal = next(s for s in result.symbols if s.name == "Animal")
    assert animal.docstring == "An animal."
    greet = next(s for s in result.symbols if s.name == "greet")
    assert greet.docstring == "Greet someone."
    # imports
    modules = [i.module for i in result.imports]
    assert "pathlib" in modules or any("pathlib" in m for m in modules)
    # variables
    var_names = [v.name for v in result.variables]
    assert "VALUE" in var_names
    # calls
    callees = [c.callee for c in result.calls]
    assert "greet" in callees
    # ranges present
    for s in result.symbols:
        assert isinstance(s.range, SourceRange)
    assert not result.has_syntax_errors


def test_javascript_extraction() -> None:
    result = extract_file("sample.js", _read("sample.js"))
    assert result is not None
    assert result.language == "javascript"
    names = {(s.name, s.kind) for s in result.symbols}
    assert ("Animal", "class") in names
    assert ("greet", "function") in names
    assert ("helper", "function") in names
    assert len(result.imports) >= 2
    assert len(result.exports) >= 1
    assert not result.has_syntax_errors


def test_typescript_extraction() -> None:
    result = extract_file("sample.ts", _read("sample.ts"))
    assert result is not None
    assert result.language == "typescript"
    names = {(s.name, s.kind) for s in result.symbols}
    assert ("Animal", "class") in names
    assert ("greet", "function") in names
    assert not result.has_syntax_errors


def test_java_extraction() -> None:
    result = extract_file("Sample.java", _read("Sample.java"))
    assert result is not None
    assert result.language == "java"
    names = {(s.name, s.kind) for s in result.symbols}
    assert ("Animal", "class") in names
    assert ("speak", "method") in names
    assert ("kind", "method") in names
    assert ("Helper", "class") in names
    assert len(result.imports) == 2
    var_names = [v.name for v in result.variables]
    assert "value" in var_names
    assert not result.has_syntax_errors


def test_go_extraction() -> None:
    result = extract_file("sample.go", _read("sample.go"))
    assert result is not None
    assert result.language == "go"
    names = {(s.name, s.kind) for s in result.symbols}
    assert ("Animal", "type") in names
    assert ("Speak", "method") in names
    assert ("Greet", "function") in names
    assert ("helper", "function") in names
    assert len(result.imports) == 2
    var_names = [v.name for v in result.variables]
    assert "Value" in var_names
    assert not result.has_syntax_errors


def test_cpp_extraction() -> None:
    result = extract_file("sample.cpp", _read("sample.cpp"))
    assert result is not None
    assert result.language == "cpp"
    names = {(s.name, s.kind) for s in result.symbols}
    assert ("Animal", "class") in names
    assert ("speak", "function") in names
    assert ("Helper", "struct") in names
    assert ("main", "function") in names
    assert len(result.imports) == 2
    assert not result.has_syntax_errors


def test_syntax_error_handling() -> None:
    broken = "def foo(\n    return 1\n"
    result = extract_file("broken.py", broken)
    assert result is not None
    assert result.has_syntax_errors is True
    assert len(result.error_ranges) >= 1
    # parser still returns partial symbols if any
    _tree, has_errors, _ranges = parse_source("python", broken.encode())
    assert has_errors is True


def test_unsupported_extension() -> None:
    assert extract_file("readme.md", "# hi") is None
    assert detect_language("foo.txt") is None


def test_symbol_index_and_resolution() -> None:
    files = [
        ("a.py", "def foo():\n    return 1\n\ndef bar():\n    foo()\n"),
        ("b.py", "from a import foo\n\ndef baz():\n    foo()\n"),
    ]
    index = build_index(files)
    assert isinstance(index, SymbolIndex)
    assert len(index.find("foo")) >= 1
    # calls captured
    assert any(c.callee == "foo" for c in index.calls)
    # resolve_call marks resolved only when unique
    for call in index.calls:
        index.resolve_call(call)
    resolved = [c for c in index.calls if c.resolved]
    assert len(resolved) >= 1


def test_incremental_reparse() -> None:
    src_v1 = "def foo():\n    return 1\n"
    src_v2 = "def foo():\n    return 2\n\ndef bar():\n    return 3\n"
    r1 = extract_file("inc.py", src_v1)
    r2 = extract_file("inc.py", src_v2)
    assert r1 is not None and r2 is not None
    assert len(r1.symbols) == 1
    assert len(r2.symbols) == 2


def test_parser_version_tracking() -> None:
    result = extract_file("sample.py", _read("sample.py"))
    assert result is not None
    assert result.parser_version == PARSER_VERSIONS["python"]
    for lang in ("javascript", "typescript", "java", "go", "cpp"):
        assert lang in PARSER_VERSIONS


def test_ranges_preserved() -> None:
    result = extract_file("sample.py", _read("sample.py"))
    assert result is not None
    greet = next(s for s in result.symbols if s.name == "greet")
    assert greet.range.start_line >= 1
    assert greet.range.end_line >= greet.range.start_line
