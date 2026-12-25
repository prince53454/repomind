"""Workflow framework."""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

StepAction = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass
class WorkflowStep:
    name: str
    description: str
    action: StepAction
    requires_approval: bool = False
    tools: list[str] = field(default_factory=list)
    failure_conditions: list[str] = field(default_factory=list)


@dataclass
class CompletionCriteria:
    description: str
    check: Callable[[dict[str, Any]], bool]


@dataclass
class WorkflowDefinition:
    id: str
    name: str
    description: str
    inputs: list[str]
    steps: list[WorkflowStep]
    completion_criteria: list[str]
    failure_conditions: list[str]
    tools: list[str] = field(default_factory=list)


@dataclass
class WorkflowRun:
    id: str
    workflow_id: str
    status: str = "running"  # running, paused, completed, failed, rejected
    current_step: int = 0
    context: dict[str, Any] = field(default_factory=dict)
    history: list[dict[str, Any]] = field(default_factory=list)
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class WorkflowEngine:
    def __init__(self, persist_dir: str | None = None) -> None:
        self.workflows: dict[str, WorkflowDefinition] = {}
        self.runs: dict[str, WorkflowRun] = {}
        self.persist_dir = persist_dir
        if persist_dir:
            os.makedirs(persist_dir, exist_ok=True)

    def register(self, wf: WorkflowDefinition) -> None:
        self.workflows[wf.id] = wf

    def start(self, workflow_id: str, inputs: dict[str, Any]) -> WorkflowRun:
        wf = self.workflows[workflow_id]
        run = WorkflowRun(
            id=str(uuid.uuid4()),
            workflow_id=workflow_id,
            context={"inputs": inputs, "workflow": wf.name},
            created_at=time.time(),
            updated_at=time.time(),
        )
        self.runs[run.id] = run
        self._persist(run)
        self._advance(run, wf)
        return run

    def _advance(self, run: WorkflowRun, wf: WorkflowDefinition) -> None:
        while run.current_step < len(wf.steps) and run.status == "running":
            step = wf.steps[run.current_step]
            if step.requires_approval:
                run.status = "paused"
                run.history.append(
                    {"step": step.name, "status": "awaiting_approval", "ts": time.time()}
                )
                self._persist(run)
                return
            try:
                result = step.action(run.context)
                run.context.update(result or {})
                run.history.append(
                    {"step": step.name, "status": "done", "ts": time.time(), "result": result}
                )
                run.current_step += 1
                run.updated_at = time.time()
            except Exception as exc:
                run.status = "failed"
                run.history.append(
                    {"step": step.name, "status": "failed", "error": str(exc), "ts": time.time()}
                )
                self._persist(run)
                return
            self._persist(run)
        if run.current_step >= len(wf.steps) and run.status == "running":
            run.status = "completed"
            run.updated_at = time.time()
            self._persist(run)

    def approve(self, run_id: str, approved: bool = True) -> WorkflowRun:
        run = self.runs[run_id]
        wf = self.workflows[run.workflow_id]
        step = wf.steps[run.current_step]
        if not step.requires_approval:
            return run
        if not approved:
            run.status = "rejected"
            run.history.append({"step": step.name, "status": "rejected", "ts": time.time()})
            self._persist(run)
            return run
        # execute the approved step
        try:
            result = step.action(run.context)
            run.context.update(result or {})
            run.history.append(
                {
                    "step": step.name,
                    "status": "approved_and_done",
                    "ts": time.time(),
                    "result": result,
                }
            )
            run.current_step += 1
            run.status = "running"
            run.updated_at = time.time()
        except Exception as exc:
            run.status = "failed"
            run.history.append(
                {"step": step.name, "status": "failed", "error": str(exc), "ts": time.time()}
            )
            self._persist(run)
            return run
        self._persist(run)
        self._advance(run, wf)
        return run

    def resume(self, run_id: str) -> WorkflowRun:
        run = self.runs[run_id]
        if run.status in ("paused",):
            # cannot auto-resume without approval
            return run
        wf = self.workflows[run.workflow_id]
        if run.status == "running":
            self._advance(run, wf)
        self._persist(run)
        return run

    def pause(self, run_id: str) -> WorkflowRun:
        run = self.runs[run_id]
        run.status = "paused"
        run.updated_at = time.time()
        self._persist(run)
        return run

    def get(self, run_id: str) -> WorkflowRun | None:
        return self.runs.get(run_id)

    def _persist(self, run: WorkflowRun) -> None:
        if self.persist_dir:
            path = os.path.join(self.persist_dir, f"{run.id}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(run.to_dict(), f, indent=2, default=str)
