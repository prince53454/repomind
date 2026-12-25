"""Retrieval benchmark metrics."""

from __future__ import annotations

import math
from collections.abc import Sequence


def recall_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    if not relevant:
        return 0.0
    top = set(retrieved[:k])
    return len(relevant & top) / len(relevant)


def mrr(relevant: set[str], retrieved: list[str]) -> float:
    for i, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    dcg = 0.0
    for i, item in enumerate(retrieved[:k], start=1):
        if item in relevant:
            dcg += 1.0 / math.log2(i + 1)
    # ideal dcg
    ideal = 0.0
    for i in range(1, min(len(relevant), k) + 1):
        ideal += 1.0 / math.log2(i + 1)
    if ideal == 0:
        return 0.0
    return dcg / ideal


def evaluate(
    queries: Sequence[tuple[str, set[str]]],
    searcher_results: dict[str, list[str]],
    k: int = 10,
) -> dict[str, float]:
    """Evaluate a method. searcher_results maps query -> retrieved ids."""
    recalls = []
    mrrs = []
    ndcgs = []
    for query, relevant in queries:
        retrieved = searcher_results.get(query, [])
        recalls.append(recall_at_k(relevant, retrieved, k))
        mrrs.append(mrr(relevant, retrieved))
        ndcgs.append(ndcg_at_k(relevant, retrieved, k))
    n = len(queries) or 1
    return {
        "recall_at_k": sum(recalls) / n,
        "mrr": sum(mrrs) / n,
        "ndcg_at_k": sum(ndcgs) / n,
    }
