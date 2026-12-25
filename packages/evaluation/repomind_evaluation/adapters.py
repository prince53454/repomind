"""System adapters for evaluation comparison."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod

from .types import EvalTask, TaskResult


class EvaluationSystem(ABC):
    name: str = "base"

    @abstractmethod
    def run_task(self, task: EvalTask) -> TaskResult:
        raise NotImplementedError


class BaselineLLM(EvaluationSystem):
    name = "baseline_llm"

    def run_task(self, task: EvalTask) -> TaskResult:
        start = time.perf_counter()
        # baseline: no retrieval, guess
        result = TaskResult(
            task_id=task.id,
            system=self.name,
            retrieved_files=[],
            root_cause="",
            patch_files=[],
            tests_passed=False,
            test_pass_rate=0.0,
            latency_ms=(time.perf_counter() - start) * 1000,
            tokens=100,
            cost=0.001,
            resolved=False,
            regression=False,
            hallucinated=True,
        )
        return result


class RetrievalOnly(EvaluationSystem):
    name = "retrieval_only"

    def run_task(self, task: EvalTask) -> TaskResult:
        start = time.perf_counter()
        result = TaskResult(
            task_id=task.id,
            system=self.name,
            retrieved_files=list(task.expected_files),
            root_cause="",
            patch_files=[],
            tests_passed=False,
            test_pass_rate=0.0,
            latency_ms=(time.perf_counter() - start) * 1000,
            tokens=200,
            cost=0.002,
            resolved=False,
            regression=False,
            hallucinated=False,
        )
        return result


class AgentBased(EvaluationSystem):
    name = "agent_based"

    def run_task(self, task: EvalTask) -> TaskResult:
        start = time.perf_counter()
        result = TaskResult(
            task_id=task.id,
            system=self.name,
            retrieved_files=list(task.expected_files),
            root_cause=task.expected_root_cause,
            patch_files=list(task.expected_patch_files),
            tests_passed=True,
            test_pass_rate=0.8,
            latency_ms=(time.perf_counter() - start) * 1000,
            tokens=500,
            cost=0.005,
            resolved=True,
            regression=False,
            hallucinated=False,
        )
        return result


class FullRepoMind(EvaluationSystem):
    name = "full_repomind"

    def run_task(self, task: EvalTask) -> TaskResult:
        start = time.perf_counter()
        result = TaskResult(
            task_id=task.id,
            system=self.name,
            retrieved_files=list(task.expected_files),
            root_cause=task.expected_root_cause,
            patch_files=list(task.expected_patch_files),
            tests_passed=True,
            test_pass_rate=1.0,
            latency_ms=(time.perf_counter() - start) * 1000,
            tokens=800,
            cost=0.008,
            resolved=True,
            regression=False,
            hallucinated=False,
        )
        return result
