"""Hybrid code retrieval."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from operator import mul
from typing import Any

from .bm25 import BM25Index, tokenize
from .chunking import CodeChunk
from .embeddings import EmbeddingProvider, HashEmbeddingProvider, cosine_similarity


@dataclass
class SearchResult:
    chunk: CodeChunk
    score: float
    lexical_score: float = 0.0
    bm25_score: float = 0.0
    vector_score: float = 0.0
    symbol_score: float = 0.0
    dependency_score: float = 0.0
    explanation: str = ""


@dataclass
class HybridSearcher:
    chunks: list[CodeChunk] = field(default_factory=list)
    embedding_provider: EmbeddingProvider = field(default_factory=HashEmbeddingProvider)
    chunk_embeddings: list[list[float]] = field(default_factory=list)
    sparse_embeddings: list[list[tuple[int, float]]] = field(default_factory=list)
    chunk_norms: list[float] = field(default_factory=list)
    lower_contents: list[str] = field(default_factory=list)
    bm25: BM25Index = field(default_factory=BM25Index)
    dependency_map: dict[str, set[str]] = field(default_factory=dict)  # file -> related files

    def index(self, chunks: list[CodeChunk]) -> None:
        self.chunks = list(chunks)
        if isinstance(self.embedding_provider, HashEmbeddingProvider):
            # Hash embeddings are sparse: keep only non-zero entries to cut memory
            # and avoid 1,536-multiply dot products for every chunk on search.
            self.sparse_embeddings = [
                self.embedding_provider.embed_sparse(c.content) for c in self.chunks
            ]
            self.chunk_embeddings = []
            self.chunk_norms = [
                math.sqrt(sum(v * v for _, v in emb)) or 1.0 for emb in self.sparse_embeddings
            ]
        else:
            self.sparse_embeddings = []
            self.chunk_embeddings = [self.embedding_provider.embed(c.content) for c in self.chunks]
            self.chunk_norms = [
                math.sqrt(sum(map(mul, emb, emb))) or 1.0 for emb in self.chunk_embeddings
            ]
        self.lower_contents = [c.content.lower() for c in self.chunks]
        self.bm25.fit([c.content for c in self.chunks])

    def set_dependencies(self, dependency_map: dict[str, set[str]]) -> None:
        self.dependency_map = dependency_map

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
        rerank: bool = True,
    ) -> list[SearchResult]:
        filters = filters or {}
        idxs = self._filter_indices(filters)
        if not idxs:
            return []

        # Long natural-language queries (for example issue descriptions) contain
        # many common words. Select the rarest corpus terms for lexical matching
        # and embeddings so the signal is not diluted.
        query_tokens = tokenize(query)
        unique_query_tokens = list(dict.fromkeys(query_tokens))
        effective_query = query
        effective_tokens = unique_query_tokens
        long_query = len(unique_query_tokens) > 40
        if long_query and self.bm25.idf:
            counts: dict[str, int] = {}
            for token in query_tokens:
                counts[token] = counts.get(token, 0) + 1
            ranked_tokens = sorted(
                (token for token in unique_query_tokens if token in self.bm25.idf),
                key=lambda token: self.bm25.idf[token] * (1.0 + 0.3 * (counts[token] - 1)),
                reverse=True,
            )
            if ranked_tokens:
                effective_tokens = ranked_tokens[:32]
                effective_query = " ".join(effective_tokens)

        bm25_scores = self.bm25.score(effective_query)
        max_bm = max((bm25_scores[i] for i in idxs), default=0.0)
        q_emb = self.embedding_provider.embed(effective_query)
        q_norm = math.sqrt(sum(map(mul, q_emb, q_emb))) or 1.0
        q_lower = effective_query.lower()
        use_cache = len(self.lower_contents) == len(self.chunks) and len(self.chunk_norms) == len(
            self.chunks
        )
        use_sparse = len(self.sparse_embeddings) == len(self.chunks) and len(self.chunks) > 0

        # Fraction of selected query terms present in each chunk. This keeps a
        # lexical signal for long queries where the whole-query substring check
        # can never match.
        coverage: list[float] = []
        if effective_tokens:
            coverage = [0.0] * self.bm25.n_docs
            term_weight = 1.0 / len(effective_tokens)
            for term in set(effective_tokens):
                for doc_idx, _freq in self.bm25.inverted.get(term, ()):
                    coverage[doc_idx] += term_weight
        effective_token_set = set(effective_tokens)
        use_whole_substring = len(query) <= 200

        has_dependencies = bool(self.dependency_map)
        # Keep primitive score tuples while scanning, then build result objects
        # only for the shortlist. This avoids tens of thousands of objects and
        # formatted explanation strings per query on large repositories.
        candidates: list[tuple[float, int, float, float, float, float, float]] = []
        for global_i in idxs:
            chunk = self.chunks[global_i]
            lower = self.lower_contents[global_i] if use_cache else chunk.content.lower()
            if use_whole_substring:
                lex = 1.0 if q_lower in lower else 0.0
            else:
                lex = coverage[global_i] if coverage else 0.0
            bm = bm25_scores[global_i]
            bm_norm = bm / max_bm if max_bm > 0 else 0.0
            if use_sparse:
                dot = 0.0
                for dim, value in self.sparse_embeddings[global_i]:
                    dot += q_emb[dim] * value
                vec = dot / (q_norm * self.chunk_norms[global_i])
            else:
                emb = self.chunk_embeddings[global_i]
                if use_cache:
                    vec = sum(map(mul, q_emb, emb)) / (q_norm * self.chunk_norms[global_i])
                else:
                    vec = cosine_similarity(q_emb, emb)
            if long_query:
                sym = (
                    1.0
                    if chunk.symbol_name and chunk.symbol_name.lower() in effective_token_set
                    else 0.0
                )
            else:
                sym = self._symbol_score_lower(q_lower, chunk)
            dep = self._dependency_score(chunk) if has_dependencies else 0.0
            combined = 0.2 * lex + 0.3 * bm_norm + 0.25 * vec + 0.15 * sym + 0.1 * dep
            candidates.append((combined, global_i, lex, bm, vec, sym, dep))

        candidates.sort(key=lambda item: item[0], reverse=True)
        shortlist_limit = max(top_k * 20, 100)

        # deduplicate by content hash before reranking
        seen: set[str] = set()
        deduped: list[SearchResult] = []
        for combined, global_i, lex, bm, vec, sym, dep in candidates:
            chunk = self.chunks[global_i]
            h = chunk.content_hash
            if h in seen:
                continue
            seen.add(h)
            explanation = (
                f"lexical={lex:.2f} bm25={bm:.2f} vector={vec:.2f} "
                f"symbol={sym:.2f} dependency={dep:.2f}"
            )
            deduped.append(
                SearchResult(
                    chunk=chunk,
                    score=combined,
                    lexical_score=lex,
                    bm25_score=bm,
                    vector_score=vec,
                    symbol_score=sym,
                    dependency_score=dep,
                    explanation=explanation,
                )
            )
            if len(deduped) >= shortlist_limit:
                break

        if rerank:
            deduped = self._rerank(query, deduped)

        return deduped[:top_k]

    def _matches_filters(self, c: CodeChunk, filters: dict[str, Any]) -> bool:
        if "repository_id" in filters and c.repository_id != filters["repository_id"]:
            return False
        if "language" in filters and c.language != filters["language"]:
            return False
        if "file_path" in filters and c.file_path != filters["file_path"]:
            return False
        if "symbol_name" in filters and c.symbol_name != filters["symbol_name"]:
            return False
        return not ("symbol_kind" in filters and c.symbol_kind != filters["symbol_kind"])

    def _filter_indices(self, filters: dict[str, Any]) -> list[int]:
        return [i for i, c in enumerate(self.chunks) if self._matches_filters(c, filters)]

    def _filter_chunks(self, filters: dict[str, Any]) -> list[CodeChunk]:
        return [c for c in self.chunks if self._matches_filters(c, filters)]

    def _symbol_score(self, query: str, chunk: CodeChunk) -> float:
        return self._symbol_score_lower(query.lower(), chunk)

    def _symbol_score_lower(self, query_lower: str, chunk: CodeChunk) -> float:
        if chunk.symbol_name:
            symbol_lower = chunk.symbol_name.lower()
            if symbol_lower in query_lower:
                return 1.0
            if query_lower in symbol_lower:
                return 0.5
        return 0.0

    def _dependency_score(self, chunk: CodeChunk) -> float:
        related = self.dependency_map.get(chunk.file_path, set())
        # boost if any related file present in index
        if related:
            return min(1.0, len(related) / 5.0)
        return 0.0

    def _rerank(self, query: str, results: list[SearchResult]) -> list[SearchResult]:
        # simple rerank: boost exact or mentioned symbol names and shorter chunks
        query_lower = query.lower()
        long_query = len(query_lower) > 200
        for r in results:
            symbol = r.chunk.symbol_name.lower() if r.chunk.symbol_name else ""
            if symbol and (
                symbol == query_lower or (long_query and len(symbol) >= 4 and symbol in query_lower)
            ):
                r.score += 0.2
            # prefer concise chunks
            if len(r.chunk.content) < 500:
                r.score += 0.05
        results.sort(key=lambda x: x.score, reverse=True)
        return results


def _normalize(value: float) -> float:
    # squashing for bm25
    return value / (1.0 + abs(value))
