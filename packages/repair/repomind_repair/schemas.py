"""Repair schemas."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RepairStep:
    order: int
    description: str
    file_path: str = ""
    rationale: str = ""


@dataclass
class RepairPlan:
    summary: str
    steps: list[RepairStep] = field(default_factory=list)
    affected_files: list[str] = field(default_factory=list)
    tests_to_run: list[str] = field(default_factory=list)
    regression_tests: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RepairPlan:
        steps = [RepairStep(**s) for s in data.get("steps", [])]
        return cls(
            summary=data.get("summary", ""),
            steps=steps,
            affected_files=data.get("affected_files", []),
            tests_to_run=data.get("tests_to_run", []),
            regression_tests=data.get("regression_tests", []),
        )


@dataclass
class Patch:
    id: str
    file_path: str
    original_content: str
    new_content: str
    diff: str
    explanation: str
    status: str = "proposed"  # proposed, approved, applied, rejected, rolled_back
    original_hash: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ChangeRecord:
    patch_id: str
    file_path: str
    action: str
    timestamp: float
    backup_path: str = ""
