"""Debugging schemas."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Hypothesis:
    id: str
    description: str
    evidence_for: list[str] = field(default_factory=list)
    evidence_against: list[str] = field(default_factory=list)
    score: float = 0.5


@dataclass
class AffectedFile:
    path: str
    lines: str = ""
    role: str = ""


@dataclass
class EvidenceItem:
    source: str
    content: str
    supports: str = ""


@dataclass
class RecommendedFix:
    description: str
    minimal_changes: list[str] = field(default_factory=list)
    tests_to_run: list[str] = field(default_factory=list)


@dataclass
class DebugReport:
    problem_summary: str
    expected_behavior: str
    actual_behavior: str
    root_cause: str
    root_cause_is_hypothesis: bool = True
    affected_files: list[AffectedFile] = field(default_factory=list)
    evidence: list[EvidenceItem] = field(default_factory=list)
    confidence: float = 0.5
    uncertainty: str = ""
    alternative_explanations: list[str] = field(default_factory=list)
    recommended_fix: RecommendedFix = field(default_factory=lambda: RecommendedFix(description=""))
    hypotheses: list[Hypothesis] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DebugReport:
        affected = [AffectedFile(**a) for a in data.get("affected_files", [])]
        evidence = [EvidenceItem(**e) for e in data.get("evidence", [])]
        fix_data = data.get("recommended_fix", {}) or {}
        fix = RecommendedFix(
            description=fix_data.get("description", ""),
            minimal_changes=fix_data.get("minimal_changes", []),
            tests_to_run=fix_data.get("tests_to_run", []),
        )
        hyps = []
        for h in data.get("hypotheses", []):
            hyps.append(
                Hypothesis(
                    id=h.get("id", ""),
                    description=h.get("description", ""),
                    evidence_for=h.get("evidence_for", []),
                    evidence_against=h.get("evidence_against", []),
                    score=h.get("score", 0.5),
                )
            )
        return cls(
            problem_summary=data.get("problem_summary", ""),
            expected_behavior=data.get("expected_behavior", ""),
            actual_behavior=data.get("actual_behavior", ""),
            root_cause=data.get("root_cause", ""),
            root_cause_is_hypothesis=data.get("root_cause_is_hypothesis", True),
            affected_files=affected,
            evidence=evidence,
            confidence=data.get("confidence", 0.5),
            uncertainty=data.get("uncertainty", ""),
            alternative_explanations=data.get("alternative_explanations", []),
            recommended_fix=fix,
            hypotheses=hyps,
        )
