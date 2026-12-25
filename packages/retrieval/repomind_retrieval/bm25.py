"""BM25 retrieval."""

from __future__ import annotations

import math
import re
from collections import Counter


def tokenize(text: str) -> list[str]:
    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text.lower())


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_lengths: list[int] = []
        self.avgdl: float = 0.0
        self.df: dict[str, int] = {}
        self.idf: dict[str, float] = {}
        self.inverted: dict[str, list[tuple[int, int]]] = {}
        self.n_docs: int = 0

    def fit(self, documents: list[str]) -> None:
        self.n_docs = len(documents)
        self.doc_lengths = []
        self.df = {}
        self.inverted = {}
        for idx, doc in enumerate(documents):
            tokens = tokenize(doc)
            self.doc_lengths.append(len(tokens))
            tf = Counter(tokens)
            for term, freq in tf.items():
                self.df[term] = self.df.get(term, 0) + 1
                self.inverted.setdefault(term, []).append((idx, freq))
        self.avgdl = (sum(self.doc_lengths) / self.n_docs) if self.n_docs else 0.0
        for term, df in self.df.items():
            self.idf[term] = math.log((self.n_docs - df + 0.5) / (df + 0.5) + 1.0)

    def score(self, query: str) -> list[float]:
        scores = [0.0] * self.n_docs
        q_tokens = tokenize(query)
        for term in q_tokens:
            if term not in self.idf:
                continue
            idf = self.idf[term]
            for idx, freq in self.inverted.get(term, []):
                dl = self.doc_lengths[idx]
                denom = freq + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1.0))
                scores[idx] += idf * (freq * (self.k1 + 1)) / denom
        return scores
