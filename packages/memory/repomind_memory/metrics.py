"""Memory evaluation metrics."""

from __future__ import annotations

from .store import MemoryStore


def memory_recall(store: MemoryStore, relevant_ids: set[str], query: str, top_k: int = 5) -> float:
    retrieved = store.retrieve(query, top_k=top_k)
    retrieved_ids = {m.id for m in retrieved}
    if not relevant_ids:
        return 0.0
    return len(retrieved_ids & relevant_ids) / len(relevant_ids)


def memory_relevance(store: MemoryStore, query: str, top_k: int = 5) -> float:
    retrieved = store.retrieve(query, top_k=top_k)
    if not retrieved:
        return 0.0
    # average cosine similarity (recomputed)
    from .store import _cosine

    sims = [_cosine(query, m.content) for m in retrieved]
    return sum(sims) / len(sims)
