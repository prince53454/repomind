"""Tests for context engineering engine."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path("packages/context-engine")))
sys.path.insert(0, str(Path("packages/retrieval")))
sys.path.insert(0, str(Path("packages/code-intelligence")))

from repomind_context_engine import ContextEngine, evaluate_context, understand_query


def test_query_understanding() -> None:
    intent = understand_query("find foo and related tests")
    assert "foo" in intent.identifiers or "foo" in intent.keywords
    assert intent.wants_tests is True


def test_context_build() -> None:
    files = {"m.py": "def foo():\n    return bar()\n\ndef bar():\n    return 1\n"}
    engine = ContextEngine(repository_id="r1", commit_sha="abc", files=files)
    res = engine.build_context("foo", token_budget=1000)
    assert len(res.items) >= 1
    assert all(it.metadata.file_path is not None for it in res.items)
    assert res.total_tokens <= 1000


def test_token_budget() -> None:
    files = {"m.py": "def foo():\n    return 1\n" * 50}
    engine = ContextEngine(repository_id="r1", commit_sha="abc", files=files)
    res = engine.build_context("foo", token_budget=50)
    assert res.total_tokens <= 50


def test_insufficient_evidence() -> None:
    engine = ContextEngine(repository_id="r1", commit_sha="abc", files={})
    res = engine.build_context("nonexistent xyz", token_budget=1000)
    assert res.insufficient_evidence is True
    assert "investigate" in res.message or "information" in res.message


def test_source_metadata() -> None:
    files = {"m.py": "def foo():\n    return 1\n"}
    engine = ContextEngine(repository_id="r1", commit_sha="abc", files=files)
    res = engine.build_context("foo", token_budget=1000)
    for it in res.items:
        assert it.evidence_id
        assert it.metadata.repository_id == "r1"


def test_evaluation() -> None:
    files = {"m.py": "def foo():\n    return 1\n"}
    engine = ContextEngine(repository_id="r1", commit_sha="abc", files=files)
    res = engine.build_context("foo", token_budget=1000)
    m = evaluate_context(res, relevant_files={"m.py"}, relevant_symbols={"foo"})
    assert 0 <= m.context_precision <= 1
    assert 0 <= m.context_recall <= 1
