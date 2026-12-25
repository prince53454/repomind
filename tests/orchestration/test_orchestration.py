"""Tests for orchestration engine."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path("packages/orchestration")))

from repomind_orchestration import OrchestrationEngine


def _initial() -> dict:
    return {
        "request": "fix bug",
        "max_iterations": 10,
        "max_tokens": 100000,
        "max_time_seconds": 60.0,
        "max_tool_calls": 50,
        "start_time": time.time(),
        "iteration_count": 0,
        "token_count": 0,
        "tool_call_count": 0,
        "cancelled": False,
    }


def test_plan_transition() -> None:
    eng = OrchestrationEngine()
    res = eng.run(_initial(), thread_id="p1")
    # should interrupt at approval (patch generated)
    assert res.get("__interrupt__") is not None or res.get("stage") in {"completed", "tested"}


def test_full_approval_flow() -> None:
    eng = OrchestrationEngine()
    res = eng.run(_initial(), thread_id="f1")
    assert res.get("__interrupt__")
    res2 = eng.resume("f1", {"approved": True})
    assert res2.get("approval_state") == "approved"
    assert res2.get("stage") == "completed"
    assert res2.get("final_report") is not None


def test_rejection_flow() -> None:
    eng = OrchestrationEngine()
    eng.run(_initial(), thread_id="r1")
    res = eng.resume("r1", {"approved": False})
    assert res.get("approval_state") == "rejected"
    assert res.get("stage") == "completed"


def test_max_iterations() -> None:
    eng = OrchestrationEngine()
    st = _initial()
    st["max_iterations"] = 0
    res = eng.run(st, thread_id="m1")
    assert res.get("stage") == "failed"
    assert "max_iterations" in (res.get("error") or "")


def test_trace_recorded() -> None:
    eng = OrchestrationEngine()
    res = eng.run(_initial(), thread_id="t1")
    # trace present in checkpointed state? Check via graph state
    trace = res.get("execution_trace", [])
    assert isinstance(trace, list)


def test_cancel() -> None:
    eng = OrchestrationEngine()
    # cancel on non-existent thread should not raise
    eng.cancel("nope")
