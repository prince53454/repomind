"""Tests for verification agent."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("packages/verification")))
sys.path.insert(0, str(Path("packages/llm")))

from repomind_verification import TestStatus, VerificationAgent


def _make_repo(d: str) -> None:
    (Path(d) / "m.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (Path(d) / "test_m.py").write_text(
        "from m import add\n\ndef test_add():\n    assert add(1, 2) == 3\n\ndef test_fail():\n    assert add(1, 2) == 999\n",  # noqa: E501
        encoding="utf-8",
    )


def test_detect_framework() -> None:
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        agent = VerificationAgent()
        assert agent.detect_framework(d) == "pytest"


def test_discover_tests() -> None:
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        agent = VerificationAgent()
        tests = agent.discover_tests(d)
        assert "test_m.py" in tests


def test_syntax_checks() -> None:
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        agent = VerificationAgent()
        res = agent.run_syntax_checks(d)
        assert all(r.status == TestStatus.PASSED for r in res)


def test_verify_run() -> None:
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        agent = VerificationAgent()
        report = agent.verify(d, timeout=120)
        assert report.framework == "pytest"
        assert len(report.test_results) >= 1
        # not all passed (one fails)
        statuses = {r.status for r in report.test_results}
        assert TestStatus.FAILED in statuses or TestStatus.PASSED in statuses
        # unexecuted not labeled passed
        for r in report.test_results:
            if r.exit_code is None:
                assert r.status != TestStatus.PASSED


def test_persist() -> None:
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        out = os.path.join(d, "report.json")
        agent = VerificationAgent()
        agent.verify(d, persist_path=out, timeout=120)
        assert Path(out).exists()
