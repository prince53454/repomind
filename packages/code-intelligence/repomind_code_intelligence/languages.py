"""Language detection and Tree-sitter parser loading."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

EXTENSION_TO_LANGUAGE = {
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".java": "java",
    ".go": "go",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".h": "cpp",
    ".c": "c",
}

PARSER_VERSIONS = {
    "python": "tree-sitter-python-0.25.0",
    "javascript": "tree-sitter-javascript-0.25.0",
    "typescript": "tree-sitter-typescript-0.23.2",
    "tsx": "tree-sitter-typescript-0.23.2",
    "java": "tree-sitter-java-0.23.5",
    "go": "tree-sitter-go-0.25.0",
    "cpp": "tree-sitter-cpp-0.23.4",
    "c": "tree-sitter-cpp-0.23.4",
}

SUPPORTED_LANGUAGES = {"python", "javascript", "typescript", "tsx", "java", "go", "cpp", "c"}


@dataclass
class LoadedParser:
    language: str
    parser: Any
    version: str


def detect_language(path: str | Path) -> str | None:
    suffix = Path(path).suffix.lower()
    return EXTENSION_TO_LANGUAGE.get(suffix)


def load_parser(language: str) -> LoadedParser:
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    module_name = {
        "python": "tree_sitter_python",
        "javascript": "tree_sitter_javascript",
        "typescript": "tree_sitter_typescript",
        "tsx": "tree_sitter_typescript",
        "java": "tree_sitter_java",
        "go": "tree_sitter_go",
        "cpp": "tree_sitter_cpp",
        "c": "tree_sitter_cpp",
    }.get(language)
    if module_name is None:
        raise ValueError(f"No module for language: {language}")

    import importlib

    mod = importlib.import_module(module_name)

    from tree_sitter import Language, Parser

    if language == "typescript":
        lang_obj = Language(mod.language_typescript())
    elif language == "tsx":
        lang_obj = Language(mod.language_tsx())
    else:
        lang_obj = Language(mod.language())

    parser = Parser(lang_obj)
    return LoadedParser(language=language, parser=parser, version=PARSER_VERSIONS[language])


_parser_cache: dict[str, LoadedParser] = {}


def get_parser(language: str) -> LoadedParser:
    if language not in _parser_cache:
        _parser_cache[language] = load_parser(language)
    return _parser_cache[language]
