"""Verification schemas."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


class TestStatus:
    PASSED = "passed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    BLOCKED = "blocked"
    NOT_EXECUTED = "not_executed"
    INCONCLUSIVE = "inconclusive"


@dataclass
class TestResult:
    name: str
    status: str = TestStatus.NOT_EXECUTED
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    duration_ms: float = 0.0
    framework: str = ""


@dataclass
class CheckResult:
    name: str
    status: str = TestStatus.NOT_EXECUTED
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    duration_ms: float = 0.0


@dataclass
class VerificationReport:
    framework: str = "unknown"
    discovered_tests: list[str] = field(default_factory=list)
    selected_tests: list[str] = field(default_factory=list)
    test_results: list[TestResult] = field(default_factory=list)
    syntax_checks: list[CheckResult] = field(default_factory=list)
    type_checks: list[CheckResult] = field(default_factory=list)
    lint_checks: list[CheckResult] = field(default_factory=list)
    coverage: dict[str, Any] = field(default_factory=dict)
    baseline_comparison: dict[str, Any] = field(default_factory=dict)
    failure_analysis: str = ""
    repair_supported: bool = False
    summary: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VerificationReport:
        return cls(
            framework=data.get("framework", "unknown"),
            discovered_tests=data.get("discovered_tests", []),
            selected_tests=data.get("selected_tests", []),
            summary=data.get("summary", ""),
            repair_supported=data.get("repair_supported", False),
            failure_analysis=data.get("failure_analysis", ""),
        )
