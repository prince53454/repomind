"""HTTP endpoints for hybrid code retrieval."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.db import DbSession
from repomind_api.models import (
    CodeChunk,
    OrganizationMembership,
    Repository,
    RepositoryFile,
    Workspace,
)
from repomind_retrieval import HybridSearcher
from repomind_retrieval.chunking import CodeChunk as RetrievalChunk
from repomind_retrieval.embeddings import HashEmbeddingProvider

router = APIRouter(tags=["retrieval"])

_MAX_CACHED_REPOS = 3
# repository_id -> (first_chunk_id, searcher, chunk key -> db chunk id)
_INDEX_CACHE: dict[
    uuid.UUID, tuple[uuid.UUID, HybridSearcher, dict[tuple[Any, ...], uuid.UUID]]
] = {}


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=10, ge=1, le=50)
    language: str | None = None
    file_path: str | None = None


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    file_path: str | None
    symbol_name: str | None
    symbol_kind: str | None
    start_line: int | None
    end_line: int | None
    score: float
    explanation: str
    content: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchHit]


def _chunk_key(chunk: RetrievalChunk) -> tuple[Any, ...]:
    return (
        chunk.file_path,
        chunk.symbol_name,
        chunk.start_line,
        chunk.end_line,
        chunk.chunk_type,
    )


async def _resolve_repository_org(db: AsyncSession, repository_id: uuid.UUID) -> uuid.UUID:
    repository = await db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    return workspace.organization_id


async def _require_org_member(
    db: AsyncSession, user_id: uuid.UUID, organization_id: uuid.UUID
) -> None:
    membership = await db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not an organization member"
        )


def _build_index_data(
    rows: list[Any],
) -> tuple[list[RetrievalChunk], dict[tuple[Any, ...], uuid.UUID]]:
    retrieval_chunks: list[RetrievalChunk] = []
    id_map: dict[tuple[Any, ...], uuid.UUID] = {}
    for row in rows:
        (
            chunk_id,
            repository_id,
            content,
            commit_sha,
            symbol_name,
            symbol_kind,
            language,
            chunk_type,
            start_line,
            end_line,
            file_path,
        ) = row
        chunk = RetrievalChunk(
            content=content,
            file_path=file_path or symbol_name or "",
            repository_id=str(repository_id),
            commit_sha=commit_sha,
            symbol_name=symbol_name,
            symbol_kind=symbol_kind,
            language=language,
            chunk_type=chunk_type or "symbol",
            start_line=start_line,
            end_line=end_line,
        )
        retrieval_chunks.append(chunk)
        id_map.setdefault(_chunk_key(chunk), chunk_id)
    return retrieval_chunks, id_map


async def _load_index(
    db: AsyncSession, repository_id: uuid.UUID
) -> tuple[HybridSearcher, dict[tuple[Any, ...], uuid.UUID]]:
    first_id = await db.scalar(
        select(CodeChunk.id).where(CodeChunk.repository_id == repository_id).limit(1)
    )
    if first_id is None:
        return HybridSearcher(embedding_provider=HashEmbeddingProvider(dimension=1536)), {}

    cached = _INDEX_CACHE.get(repository_id)
    if cached is not None and cached[0] == first_id:
        # Refresh recency for simple LRU eviction.
        _INDEX_CACHE.pop(repository_id, None)
        _INDEX_CACHE[repository_id] = cached
        return cached[1], cached[2]

    rows = list(
        await db.execute(
            select(
                CodeChunk.id,
                CodeChunk.repository_id,
                CodeChunk.content,
                CodeChunk.commit_sha,
                CodeChunk.symbol_name,
                CodeChunk.symbol_kind,
                CodeChunk.language,
                CodeChunk.chunk_type,
                CodeChunk.start_line,
                CodeChunk.end_line,
                RepositoryFile.path,
            )
            .select_from(CodeChunk)
            .outerjoin(RepositoryFile, RepositoryFile.id == CodeChunk.file_id)
            .where(CodeChunk.repository_id == repository_id)
        )
    )
    retrieval_chunks, id_map = await asyncio.to_thread(_build_index_data, rows)
    del rows

    searcher = HybridSearcher(embedding_provider=HashEmbeddingProvider(dimension=1536))
    await asyncio.to_thread(searcher.index, retrieval_chunks)

    if len(_INDEX_CACHE) >= _MAX_CACHED_REPOS and repository_id not in _INDEX_CACHE:
        oldest = next(iter(_INDEX_CACHE))
        _INDEX_CACHE.pop(oldest, None)
    _INDEX_CACHE[repository_id] = (first_id, searcher, id_map)
    return searcher, id_map


async def load_search_index(
    db: AsyncSession, repository_id: uuid.UUID
) -> tuple[HybridSearcher, dict[tuple[Any, ...], uuid.UUID]]:
    """Public wrapper used by other services to reuse the cached search index."""
    return await _load_index(db, repository_id)


def invalidate_search_index(repository_id: uuid.UUID) -> None:
    """Drop a cached repository index after new chunks are ingested."""
    _INDEX_CACHE.pop(repository_id, None)


@router.post("/repositories/{repository_id}/search", response_model=SearchResponse)
async def search_code(
    repository_id: uuid.UUID,
    payload: SearchRequest,
    user: CurrentUser,
    db: DbSession,
) -> SearchResponse:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)

    searcher, id_map = await _load_index(db, repository_id)

    filters: dict[str, Any] = {}
    if payload.language:
        filters["language"] = payload.language
    if payload.file_path:
        filters["file_path"] = payload.file_path

    results = await asyncio.to_thread(
        searcher.search, payload.query, top_k=payload.top_k, filters=filters
    )

    hits: list[SearchHit] = []
    for result in results:
        matched_id = id_map.get(_chunk_key(result.chunk))
        if matched_id is None:
            continue
        hits.append(
            SearchHit(
                chunk_id=matched_id,
                file_path=result.chunk.file_path,
                symbol_name=result.chunk.symbol_name,
                symbol_kind=result.chunk.symbol_kind,
                start_line=result.chunk.start_line,
                end_line=result.chunk.end_line,
                score=result.score,
                explanation=result.explanation,
                content=result.chunk.content,
            )
        )

    return SearchResponse(query=payload.query, results=hits)
