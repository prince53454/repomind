"""Context engineering engine."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from repomind_code_intelligence import DependencyGraph
from repomind_retrieval import HybridSearcher, chunk_repository

from .query import understand_query
from .types import ContextItem, ContextResult, QueryIntent, SourceMetadata


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _make_evidence_id(meta: SourceMetadata, content: str) -> str:
    key = f"{meta.file_path}:{meta.start_line}:{meta.end_line}:{hashlib.sha256(content.encode()).hexdigest()[:8]}"  # noqa: E501
    return hashlib.sha256(key.encode()).hexdigest()[:16]


class ContextEngine:
    def __init__(
        self,
        repository_id: str | None = None,
        commit_sha: str | None = None,
        files: dict[str, str] | None = None,
        graph: DependencyGraph | None = None,
        commits: list[dict[str, Any]] | None = None,
        test_files: dict[str, str] | None = None,
        error_logs: list[str] | None = None,
    ) -> None:
        self.repository_id = repository_id
        self.commit_sha = commit_sha
        self.files = files or {}
        self.graph = graph
        self.commits = commits or []
        self.test_files = test_files or {}
        self.error_logs = error_logs or []

    def build_context(self, query: str, token_budget: int = 4000) -> ContextResult:
        start = time.perf_counter()
        intent = understand_query(query)
        result = ContextResult(query=query, intent=intent, budget=token_budget)

        items: list[ContextItem] = []

        # 1. Symbol-aware retrieval via hybrid search over code chunks
        file_list = list(self.files.items())
        chunks = chunk_repository(
            file_list, repository_id=self.repository_id, commit_sha=self.commit_sha
        )
        searcher = HybridSearcher()
        searcher.index(chunks)
        search_results = searcher.search(query, top_k=20)
        for sr in search_results:
            meta = SourceMetadata(
                repository_id=self.repository_id,
                commit_sha=self.commit_sha,
                file_path=sr.chunk.file_path,
                symbol_name=sr.chunk.symbol_name,
                language=sr.chunk.language,
                start_line=sr.chunk.start_line,
                end_line=sr.chunk.end_line,
            )
            item = ContextItem(
                content=sr.chunk.content,
                kind="code",
                metadata=meta,
                score=sr.score,
                token_count=_estimate_tokens(sr.chunk.content),
            )
            item.evidence_id = _make_evidence_id(meta, item.content)
            items.append(item)

        # 2. Dependency expansion
        if intent.wants_dependencies and self.graph is not None:
            items.extend(self._dependency_context(query, intent))

        # 3. Related test retrieval (always consider tests)
        items.extend(self._test_context(query))

        # 4. Commit history
        if intent.wants_history:
            items.extend(self._commit_context(query))

        # 5. Error logs
        if intent.wants_errors:
            items.extend(self._error_context(query))

        # Deduplicate by content hash
        items = self._dedupe(items)

        # Rank
        items.sort(key=lambda x: x.score, reverse=True)

        # Token budget management with compression
        selected: list[ContextItem] = []
        used = 0
        for item in items:
            if used + item.token_count <= token_budget:
                selected.append(item)
                used += item.token_count
            else:
                # try compression
                compressed_content = self._compress(item.content, token_budget - used)
                if compressed_content and len(compressed_content) < len(item.content):
                    new_item = ContextItem(
                        content=compressed_content,
                        kind=item.kind,
                        metadata=item.metadata,
                        score=item.score * 0.9,
                        token_count=_estimate_tokens(compressed_content),
                        evidence_id=item.evidence_id,
                        compressed=True,
                    )
                    if used + new_item.token_count <= token_budget:
                        selected.append(new_item)
                        used += new_item.token_count
                # else skip

        result.items = selected
        result.total_tokens = used
        result.truncated = len(selected) < len(items)
        result.latency_ms = (time.perf_counter() - start) * 1000

        # Insufficient evidence check
        if not selected or (len(selected) < 3 and used < token_budget // 4):
            result.insufficient_evidence = True
            result.message = (
                "Evidence is insufficient to answer fully. "
                "Request more information or investigate further."
            )

        return result

    def _dependency_context(self, query: str, intent: QueryIntent) -> list[ContextItem]:
        items: list[ContextItem] = []
        if self.graph is None:
            return items
        # find nodes matching identifiers
        for ident in intent.identifiers:
            matching = [nid for nid, n in self.graph.nodes.items() if n.name == ident]
            for nid in matching:
                downstream = self.graph.downstream(nid)
                for dep_id in list(downstream)[:5]:
                    node = self.graph.nodes.get(dep_id)
                    if node is None or not node.file_path:
                        continue
                    content = self.files.get(node.file_path, "")
                    if not content:
                        continue
                    meta = SourceMetadata(
                        repository_id=self.repository_id,
                        commit_sha=self.commit_sha,
                        file_path=node.file_path,
                        symbol_name=node.name,
                        language=None,
                    )
                    item = ContextItem(
                        content=content[:1000],
                        kind="dependency",
                        metadata=meta,
                        score=0.6,
                        token_count=_estimate_tokens(content[:1000]),
                    )
                    item.evidence_id = _make_evidence_id(meta, item.content)
                    items.append(item)
        return items

    def _test_context(self, query: str) -> list[ContextItem]:
        items: list[ContextItem] = []
        for path, content in self.test_files.items():
            if query.lower() in content.lower() or any(
                kw in content.lower() for kw in query.lower().split()
            ):
                meta = SourceMetadata(
                    repository_id=self.repository_id,
                    commit_sha=self.commit_sha,
                    file_path=path,
                    language=None,
                )
                item = ContextItem(
                    content=content[:1500],
                    kind="test",
                    metadata=meta,
                    score=0.5,
                    token_count=_estimate_tokens(content[:1500]),
                )
                item.evidence_id = _make_evidence_id(meta, item.content)
                items.append(item)
        return items[:5]

    def _commit_context(self, query: str) -> list[ContextItem]:
        items: list[ContextItem] = []
        for commit in self.commits[:10]:
            msg = commit.get("message", "")
            if query.lower() in msg.lower() or not query:
                content = f"Commit {commit.get('sha', '')[:8]}: {msg}"
                meta = SourceMetadata(
                    repository_id=self.repository_id,
                    commit_sha=commit.get("sha"),
                    file_path=None,
                )
                item = ContextItem(
                    content=content,
                    kind="commit",
                    metadata=meta,
                    score=0.4,
                    token_count=_estimate_tokens(content),
                )
                item.evidence_id = _make_evidence_id(meta, item.content)
                items.append(item)
        return items[:5]

    def _error_context(self, query: str) -> list[ContextItem]:
        items: list[ContextItem] = []
        for log in self.error_logs:
            if True:
                meta = SourceMetadata(repository_id=self.repository_id)
                item = ContextItem(
                    content=log[:1000],
                    kind="error",
                    metadata=meta,
                    score=0.7,
                    token_count=_estimate_tokens(log[:1000]),
                )
                item.evidence_id = _make_evidence_id(meta, item.content)
                items.append(item)
        return items[:5]

    def _dedupe(self, items: list[ContextItem]) -> list[ContextItem]:
        seen: set[str] = set()
        out: list[ContextItem] = []
        for item in items:
            h = hashlib.sha256(item.content.encode()).hexdigest()
            if h in seen:
                continue
            seen.add(h)
            out.append(item)
        return out

    def _compress(self, content: str, remaining_tokens: int) -> str:
        if remaining_tokens <= 0:
            return ""
        # keep first N chars proportional to tokens
        max_chars = remaining_tokens * 4
        if len(content) <= max_chars:
            return content
        return content[:max_chars] + "\n... [truncated]"
