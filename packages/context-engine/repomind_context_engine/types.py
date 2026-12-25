"""Context engineering types."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SourceMetadata:
    repository_id: str | None = None
    commit_sha: str | None = None
    file_path: str | None = None
    symbol_name: str | None = None
    language: str | None = None
    start_line: int | None = None
    end_line: int | None = None


@dataclass
class ContextItem:
    content: str
    kind: str  # code, test, commit, error, symbol, dependency
    metadata: SourceMetadata
    score: float = 0.0
    token_count: int = 0
    evidence_id: str = ""
    compressed: bool = False


@dataclass
class QueryIntent:
    raw: str
    keywords: list[str] = field(default_factory=list)
    identifiers: list[str] = field(default_factory=list)
    wants_tests: bool = False
    wants_history: bool = False
    wants_errors: bool = False
    wants_dependencies: bool = False


@dataclass
class ContextResult:
    query: str
    intent: QueryIntent
    items: list[ContextItem] = field(default_factory=list)
    total_tokens: int = 0
    budget: int = 0
    truncated: bool = False
    insufficient_evidence: bool = False
    message: str = ""
    latency_ms: float = 0.0


@dataclass
class EvaluationMetrics:
    context_precision: float = 0.0
    context_recall: float = 0.0
    token_efficiency: float = 0.0
    retrieval_latency_ms: float = 0.0
    relevant_file_coverage: float = 0.0
