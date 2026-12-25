"""Tests for advanced workflows."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("packages/workflows")))

from repomind_workflows import WorkflowEngine, register_all


def test_all_workflows_registered() -> None:
    engine = WorkflowEngine()
    register_all(engine)
    assert len(engine.workflows) == 12
    expected = {
        "multi_file_bug_investigation",
        "cross_module_debugging",
        "refactoring_recommendations",
        "dependency_upgrade_analysis",
        "test_coverage_improvement",
        "performance_investigation",
        "architecture_analysis",
        "pull_request_review",
        "commit_regression_analysis",
        "change_impact_prediction",
        "documentation_generation",
        "issue_to_patch",
    }
    assert set(engine.workflows.keys()) == expected


def test_simple_workflow_completes() -> None:
    engine = WorkflowEngine()
    register_all(engine)
    run = engine.start("multi_file_bug_investigation", {"problem": "bug", "files": ["a.py"]})
    assert run.status == "completed"
    assert run.context.get("report") is not None


def test_issue_to_patch_requires_approval() -> None:
    engine = WorkflowEngine()
    register_all(engine)
    run = engine.start("issue_to_patch", {"issue": "fix", "files": ["a.py"]})
    assert run.status == "paused"
    # approve
    run = engine.approve(run.id, approved=True)
    assert run.status == "completed"
    assert run.context.get("applied") is True


def test_issue_to_patch_rejection() -> None:
    engine = WorkflowEngine()
    register_all(engine)
    run = engine.start("issue_to_patch", {"issue": "fix", "files": ["a.py"]})
    assert run.status == "paused"
    run = engine.approve(run.id, approved=False)
    assert run.status == "rejected"


def test_persistence() -> None:
    with tempfile.TemporaryDirectory() as d:
        engine = WorkflowEngine(persist_dir=d)
        register_all(engine)
        run = engine.start("architecture_analysis", {"files": ["a.py"]})
        assert run.status == "completed"
        files = os.listdir(d)
        assert any(f.endswith(".json") for f in files)


def test_all_workflows_run() -> None:
    engine = WorkflowEngine()
    register_all(engine)
    for wid in engine.workflows:
        run = engine.start(
            wid,
            {
                "problem": "x",
                "files": ["a.py"],
                "dependencies": [],
                "commits": [],
                "change": "x",
                "diff": "",
                "issue": "x",
            },
        )
        # issue_to_patch pauses; approve it
        if run.status == "paused":
            run = engine.approve(run.id, approved=True)
        assert run.status in ("completed",), f"{wid} -> {run.status}"
