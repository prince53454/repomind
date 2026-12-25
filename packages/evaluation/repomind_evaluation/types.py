"""Evaluation types."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class EvalTask:
    id: str
    category: str
    description: str
    repository: str = ""
    issue: str = ""
    expected_files: list[str] = field(default_factory=list)
    expected_root_cause: str = ""
    expected_patch_files: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    task_id: str
    system: str
    retrieved_files: list[str] = field(default_factory=list)
    root_cause: str = ""
    patch_files: list[str] = field(default_factory=list)
    tests_passed: bool = False
    test_pass_rate: float = 0.0
    latency_ms: float = 0.0
    tokens: int = 0
    cost: float = 0.0
    resolved: bool = False
    regression: bool = False
    hallucinated: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SystemComparison:
    systems: list[str]
    results: dict[str, list[TaskResult]] = field(default_factory=dict)
    metrics: dict[str, dict[str, float]] = field(default_factory=dict)
