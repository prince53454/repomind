"""Evaluation runner."""

from __future__ import annotations

from .adapters import EvaluationSystem
from .datasets import all_tasks
from .metrics import compute_all
from .types import EvalTask, SystemComparison, TaskResult


class EvaluationRunner:
    def __init__(
        self, systems: list[EvaluationSystem], tasks: list[EvalTask] | None = None
    ) -> None:
        self.systems = systems
        self.tasks = tasks or all_tasks()

    def run(self) -> SystemComparison:
        comparison = SystemComparison(systems=[s.name for s in self.systems])
        for system in self.systems:
            results: list[TaskResult] = []
            for task in self.tasks:
                results.append(system.run_task(task))
            comparison.results[system.name] = results
            comparison.metrics[system.name] = compute_all(results, self.tasks)
        return comparison
