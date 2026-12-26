"""HTTP endpoints for hybrid code retrieval.

Search runs in PostgreSQL: a full-text index shortlists lexical candidates,
pgvector ranks those candidates by embedding similarity, and both rankings are
fused. No repository is loaded into API memory, so huge repositories stay
bounded and do not need a large in-memory index or a costly vector index build.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.db import DbSession
from repomind_api.models import (
    CodeChunk,
    Embedding,
    OrganizationMembership,
    Repository,
    RepositoryFile,
    Workspace,
)
from repomind_retrieval.embeddings import HashEmbeddingProvider

router = APIRouter(tags=["retrieval"])

EMBEDDING_DIMENSION = 1536
_CANDIDATE_MULTIPLIER = 20
_MIN_CANDIDATES = 200
_MAX_OR_TOKENS = 16
_RRF_K = 60
# PostgreSQL limits a tsvector to 1 MB. Indexing only the start of each chunk
# keeps huge generated files from exceeding that limit.
_FTS_CONTENT_LIMIT = 20000


@dataclass
class CodeSearchHit:
    chunk_id: uuid.UUID
    file_path: str | None
    symbol_name: str | None
    symbol_kind: str | None
    start_line: int | None
    end_line: int | None
    score: float
    explanation: str
    content: str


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


async def _lexical_candidates(
    db: AsyncSession,
    repository_id: uuid.UUID,
    ts_query: object,
    *,
    limit: int,
    language: str | None,
    file_path: str | None,
) -> list[tuple[uuid.UUID, float]]:
    ts_vector = func.to_tsvector("simple", func.left(CodeChunk.content, _FTS_CONTENT_LIMIT))
    rank = func.ts_rank_cd(ts_vector, ts_query).label("rank")
    statement = (
        select(CodeChunk.id, rank)
        .outerjoin(RepositoryFile, RepositoryFile.id == CodeChunk.file_id)
        .where(CodeChunk.repository_id == repository_id, ts_vector.op("@@")(ts_query))
    )
    if language:
        statement = statement.where(CodeChunk.language == language)
    if file_path:
        statement = statement.where(RepositoryFile.path == file_path)
    statement = statement.order_by(rank.desc()).limit(limit)
    rows = (await db.execute(statement)).all()
    return [(row[0], float(row[1] or 0.0)) for row in rows]


async def search_repository(
    db: AsyncSession,
    repository_id: uuid.UUID,
    query: str,
    *,
    top_k: int = 10,
    language: str | None = None,
    file_path: str | None = None,
) -> list[CodeSearchHit]:
    """Hybrid semantic + lexical search limited to one repository."""
    candidate_limit = max(top_k * _CANDIDATE_MULTIPLIER, _MIN_CANDIDATES)

    # Lexical shortlist: first require all query terms, then relax to any term
    # so natural-language queries still produce candidates.
    lexical_rows = await _lexical_candidates(
        db,
        repository_id,
        func.plainto_tsquery("simple", query),
        limit=candidate_limit,
        language=language,
        file_path=file_path,
    )
    if len(lexical_rows) < top_k:
        tokens = list(dict.fromkeys(re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,}", query.lower())))
        if tokens:
            or_query = func.to_tsquery("simple", " | ".join(tokens[:_MAX_OR_TOKENS]))
            or_rows = await _lexical_candidates(
                db,
                repository_id,
                or_query,
                limit=candidate_limit,
                language=language,
                file_path=file_path,
            )
            if len(or_rows) > len(lexical_rows):
                lexical_rows = or_rows

    # Semantic ranking over the shortlist only. When no lexical candidate
    # exists, fall back to an exact scan over the repository's embeddings,
    # which is slower but stays inside PostgreSQL memory.
    query_vector = HashEmbeddingProvider(dimension=EMBEDDING_DIMENSION).embed(query)
    distance = Embedding.embedding.cosine_distance(query_vector)
    semantic_stmt = (
        select(CodeChunk.id, distance.label("distance"))
        .join(Embedding, Embedding.chunk_id == CodeChunk.id)
        .outerjoin(RepositoryFile, RepositoryFile.id == CodeChunk.file_id)
        .where(CodeChunk.repository_id == repository_id)
    )
    if language:
        semantic_stmt = semantic_stmt.where(CodeChunk.language == language)
    if file_path:
        semantic_stmt = semantic_stmt.where(RepositoryFile.path == file_path)
    lexical_ids = [chunk_id for chunk_id, _rank in lexical_rows]
    if lexical_ids:
        semantic_stmt = semantic_stmt.where(CodeChunk.id.in_(lexical_ids))
        semantic_stmt = semantic_stmt.order_by(distance.asc()).limit(len(lexical_ids))
    else:
        semantic_stmt = semantic_stmt.order_by(distance.asc()).limit(candidate_limit)
    semantic_rows = (await db.execute(semantic_stmt)).all()

    semantic_ranks: dict[uuid.UUID, int] = {}
    lexical_ranks: dict[uuid.UUID, int] = {}
    fused: dict[uuid.UUID, float] = {}
    for rank, (chunk_id, _dist) in enumerate(semantic_rows, start=1):
        if chunk_id in semantic_ranks:
            continue
        semantic_ranks[chunk_id] = rank
        fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (_RRF_K + rank)
    for rank, (chunk_id, _score) in enumerate(lexical_rows, start=1):
        if chunk_id in lexical_ranks:
            continue
        lexical_ranks[chunk_id] = rank
        fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (_RRF_K + rank)

    if not fused:
        return []
    selected = sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)[:top_k]
    rows = (
        await db.execute(
            select(CodeChunk, RepositoryFile.path)
            .outerjoin(RepositoryFile, RepositoryFile.id == CodeChunk.file_id)
            .where(CodeChunk.id.in_(selected))
        )
    ).all()
    by_id = {chunk.id: (chunk, path) for chunk, path in rows}

    hits: list[CodeSearchHit] = []
    for chunk_id in selected:
        loaded = by_id.get(chunk_id)
        if loaded is None:
            continue
        chunk, path = loaded
        parts: list[str] = []
        if chunk_id in semantic_ranks:
            parts.append(f"semantic rank {semantic_ranks[chunk_id]}")
        if chunk_id in lexical_ranks:
            parts.append(f"text rank {lexical_ranks[chunk_id]}")
        hits.append(
            CodeSearchHit(
                chunk_id=chunk_id,
                file_path=path,
                symbol_name=chunk.symbol_name,
                symbol_kind=chunk.symbol_kind,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                score=round(fused[chunk_id] * _RRF_K, 4),
                explanation="Matched by " + " and ".join(parts),
                content=chunk.content,
            )
        )
    return hits


@router.post("/repositories/{repository_id}/search", response_model=SearchResponse)
async def search_code(
    repository_id: uuid.UUID,
    payload: SearchRequest,
    user: CurrentUser,
    db: DbSession,
) -> SearchResponse:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)

    results = await search_repository(
        db,
        repository_id,
        payload.query,
        top_k=payload.top_k,
        language=payload.language,
        file_path=payload.file_path,
    )
    return SearchResponse(
        query=payload.query,
        results=[
            SearchHit(
                chunk_id=hit.chunk_id,
                file_path=hit.file_path,
                symbol_name=hit.symbol_name,
                symbol_kind=hit.symbol_kind,
                start_line=hit.start_line,
                end_line=hit.end_line,
                score=hit.score,
                explanation=hit.explanation,
                content=hit.content,
            )
            for hit in results
        ],
    )
