"""Structured output schemas for specialized agents."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SubTask:
    id: str
    title: str
    description: str


@dataclass
class EvidenceRef:
    file_path: str
    start_line: int | None = None
    end_line: int | None = None
    snippet: str | None = None


@dataclass
class PlannerResult:
    objective: str
    missing_information: list[str] = field(default_factory=list)
    subtasks: list[SubTask] = field(default_factory=list)
    relevant_areas: list[str] = field(default_factory=list)
    selected_tools: list[str] = field(default_factory=list)
    completion_criteria: list[str] = field(default_factory=list)
    investigation_plan: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlannerResult:
        subtasks = [SubTask(**s) for s in data.get("subtasks", [])]
        return cls(
            objective=data.get("objective", ""),
            missing_information=data.get("missing_information", []),
            subtasks=subtasks,
            relevant_areas=data.get("relevant_areas", []),
            selected_tools=data.get("selected_tools", []),
            completion_criteria=data.get("completion_criteria", []),
            investigation_plan=data.get("investigation_plan", []),
        )


@dataclass
class Finding:
    title: str
    description: str
    kind: str = "fact"  # fact | hypothesis
    confidence: float = 0.5
    uncertainty: str = ""
    evidence: list[EvidenceRef] = field(default_factory=list)


@dataclass
class FailureLocation:
    file_path: str
    line: int | None = None
    reason: str = ""


@dataclass
class CodeAnalystResult:
    summary: str
    findings: list[Finding] = field(default_factory=list)
    failure_locations: list[FailureLocation] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    test_connections: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CodeAnalystResult:
        findings = []
        for f in data.get("findings", []):
            ev = [EvidenceRef(**e) for e in f.get("evidence", [])]
            findings.append(
                Finding(
                    title=f.get("title", ""),
                    description=f.get("description", ""),
                    kind=f.get("kind", "fact"),
                    confidence=f.get("confidence", 0.5),
                    uncertainty=f.get("uncertainty", ""),
                    evidence=ev,
                )
            )
        failures = [FailureLocation(**fl) for fl in data.get("failure_locations", [])]
        return cls(
            summary=data.get("summary", ""),
            findings=findings,
            failure_locations=failures,
            dependencies=data.get("dependencies", []),
            test_connections=data.get("test_connections", []),
        )
