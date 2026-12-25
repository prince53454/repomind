"""Context quality evaluation."""

from __future__ import annotations

from .types import ContextResult, EvaluationMetrics


def evaluate_context(
    result: ContextResult,
    relevant_files: set[str],
    relevant_symbols: set[str],
    latency_ms: float | None = None,
) -> EvaluationMetrics:
    metrics = EvaluationMetrics()
    retrieved_files = {item.metadata.file_path for item in result.items if item.metadata.file_path}
    {item.metadata.symbol_name for item in result.items if item.metadata.symbol_name}

    if relevant_files:
        metrics.context_recall = len(relevant_files & retrieved_files) / len(relevant_files)
        metrics.relevant_file_coverage = metrics.context_recall
    if retrieved_files:
        metrics.context_precision = len(relevant_files & retrieved_files) / len(retrieved_files)
    if result.total_tokens > 0 and result.budget > 0:
        metrics.token_efficiency = result.total_tokens / result.budget
    metrics.retrieval_latency_ms = latency_ms if latency_ms is not None else result.latency_ms
    return metrics
