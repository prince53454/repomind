"""Embedding generation and versioning."""

from __future__ import annotations

import hashlib
import math
from functools import lru_cache
from typing import Protocol


class EmbeddingProvider(Protocol):
    model_name: str
    dimension: int

    def embed(self, text: str) -> list[float]: ...

    def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


@lru_cache(maxsize=100_000)
def _token_bucket(token: str, dimension: int) -> tuple[int, float]:
    h = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
    return h % dimension, 1.0 if (h // dimension) % 2 == 0 else -1.0


class HashEmbeddingProvider:
    """Deterministic hash-based embedding (for tests/offline use)."""

    def __init__(self, dimension: int = 64, model_name: str = "hash-embedding-v1") -> None:
        self.dimension = dimension
        self.model_name = model_name

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dimension
        dimension = self.dimension
        for token in text.lower().split():
            idx, sign = _token_bucket(token, dimension)
            vec[idx] += sign
        # normalize
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_sparse(self, text: str) -> list[tuple[int, float]]:
        """Return only the non-zero (dimension, value) entries of the embedding."""
        buckets: dict[int, float] = {}
        dimension = self.dimension
        for token in text.lower().split():
            idx, sign = _token_bucket(token, dimension)
            buckets[idx] = buckets.get(idx, 0.0) + sign
        norm = math.sqrt(sum(v * v for v in buckets.values())) or 1.0
        return [(idx, value / norm) for idx, value in buckets.items() if value != 0.0]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)
