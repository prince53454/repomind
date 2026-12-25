"""Review and security schemas."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Finding:
    id: str
    title: str
    severity: str  # info, low, medium, high, critical
    evidence: str
    file_path: str
    line: int | None = None
    explanation: str = ""
    remediation: str = ""
    confidence: float = 0.5
    confirmed: bool = False
    category: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class ReviewReport:
    summary: str = ""
    findings: list[Finding] = field(default_factory=list)
    score: float = 0.0
    categories: dict[str, int] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReviewReport:
        findings = [Finding(**f) for f in data.get("findings", [])]
        return cls(
            summary=data.get("summary", ""),
            findings=findings,
            score=data.get("score", 0.0),
            categories=data.get("categories", {}),
        )


@dataclass
class SecurityReport:
    summary: str = ""
    findings: list[Finding] = field(default_factory=list)
    scanner_results: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SecurityReport:
        findings = [Finding(**f) for f in data.get("findings", [])]
        return cls(
            summary=data.get("summary", ""),
            findings=findings,
            scanner_results=data.get("scanner_results", {}),
        )
