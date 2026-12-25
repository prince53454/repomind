"""Tests for research experiment."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path("packages/research")))

from repomind_research import run_experiment


def test_run_experiment() -> None:
    res = run_experiment()
    assert "methods" in res
    assert "keyword" in res["methods"]
    assert (
        res["methods"]["dep_aware_1hop"]["recall@3"] >= res["methods"]["naive_filename"]["recall@3"]
    )
