"""Tests for evaluation platform."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("packages/evaluation")))

from repomind_evaluation import (
    EvaluationRunner,
    all_tasks,
    blind_compare,
    compute_all,
    record_human_judgment,
    summary,
    to_html,
    to_json,
)
from repomind_evaluation.metrics import mrr, precision_at_k, recall_at_k


def test_metrics_basic() -> None:
    retrieved = ["a.py", "b.py", "c.py"]
    relevant = ["a.py", "c.py"]
    assert recall_at_k(retrieved, relevant, 2) == 0.5
    assert mrr(retrieved, relevant) == 1.0
    assert precision_at_k(retrieved, relevant, 2) == 0.5


def test_runner() -> None:
    from repomind_evaluation.adapters import BaselineLLM, FullRepoMind

    runner = EvaluationRunner([BaselineLLM(), FullRepoMind()])
    comp = runner.run()
    assert "baseline_llm" in comp.results
    assert "full_repomind" in comp.results
    m = comp.metrics["full_repomind"]
    assert m["resolved_issue_rate"] == 1.0
    assert m["recall@5"] == 1.0


def test_report_json_html() -> None:
    from repomind_evaluation.adapters import FullRepoMind

    runner = EvaluationRunner([FullRepoMind()])
    comp = runner.run()
    with tempfile.TemporaryDirectory() as d:
        jp = os.path.join(d, "r.json")
        hp = os.path.join(d, "r.html")
        to_json(comp, jp)
        to_html(comp, hp)
        assert Path(jp).exists()
        assert Path(hp).exists()
        data = json.loads(Path(jp).read_text())
        assert "metrics" in data


def test_summary() -> None:
    from repomind_evaluation.adapters import BaselineLLM

    runner = EvaluationRunner([BaselineLLM()])
    comp = runner.run()
    s = summary(comp)
    assert "baseline_llm" in s


def test_human_eval() -> None:
    out = {"sysA": "answer A", "sysB": "answer B"}
    blinded = blind_compare(out)
    assert len(blinded) == 2
    tally = record_human_judgment([{"winner": "sysA"}, {"winner": "sysA"}])
    assert tally["sysA"] == 2


def test_compute_all() -> None:
    from repomind_evaluation.adapters import FullRepoMind

    runner = EvaluationRunner([FullRepoMind()])
    comp = runner.run()
    m = compute_all(comp.results["full_repomind"], all_tasks())
    assert "hallucination_rate" in m
