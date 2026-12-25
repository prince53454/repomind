"""Memory schemas."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


class MemoryCategory:
    ARCHITECTURE = "architecture"
    SYMBOLS = "symbols"
    DEPENDENCIES = "dependencies"
    INVESTIGATIONS = "investigations"
    ROOT_CAUSES = "root_causes"
    ACCEPTED_PATCHES = "accepted_patches"
    REJECTED_PATCHES = "rejected_patches"
    TEST_OUTCOMES = "test_outcomes"
    PREFERENCES = "preferences"
    CONVENTIONS = "conventions"


class MemoryKind:
    FACT = "fact"
    HYPOTHESIS = "hypothesis"
    OUTDATED = "outdated"


@dataclass
class MemoryProvenance:
    source: str = ""
    commit_sha: str | None = None
    evidence: str = ""
    created_by: str = ""


@dataclass
class MemoryItem:
    id: str
    category: str
    content: str
    kind: str = MemoryKind.FACT
    provenance: MemoryProvenance = field(default_factory=MemoryProvenance)
    tags: list[str] = field(default_factory=list)
    created_at: float = 0.0
    expires_at: float | None = None
    invalidated: bool = False
    superseded_by: str | None = None
    repository_id: str | None = None

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemoryItem:
        prov = MemoryProvenance(**data.get("provenance", {}))
        return cls(
            id=data.get("id", ""),
            category=data.get("category", ""),
            content=data.get("content", ""),
            kind=data.get("kind", MemoryKind.FACT),
            provenance=prov,
            tags=data.get("tags", []),
            created_at=data.get("created_at", 0.0),
            expires_at=data.get("expires_at"),
            invalidated=data.get("invalidated", False),
            superseded_by=data.get("superseded_by"),
            repository_id=data.get("repository_id"),
        )
