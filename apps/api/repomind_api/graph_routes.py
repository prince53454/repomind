"""HTTP endpoints for repository dependency graph."""

from __future__ import annotations

import uuid
from math import ceil

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.db import DbSession
from repomind_api.models import (
    CodeDependency,
    CodeSymbol,
    OrganizationMembership,
    Repository,
    Workspace,
)
from repomind_api.schemas import PagedResponse

router = APIRouter(tags=["graph"])


class SymbolResponse(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    file_id: uuid.UUID | None
    name: str
    kind: str
    signature: str | None
    start_line: int | None
    end_line: int | None


class DependencyResponse(BaseModel):
    id: uuid.UUID
    source_symbol_id: uuid.UUID | None
    target_symbol_id: uuid.UUID | None
    target_name: str | None
    dependency_type: str


class GraphNodeResponse(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    file_id: uuid.UUID | None


class GraphEdgeResponse(BaseModel):
    source: uuid.UUID | None
    target: uuid.UUID | None
    target_name: str | None
    type: str


class GraphVisualizationResponse(BaseModel):
    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]
    total_nodes: int = 0
    total_edges: int = 0
    truncated: bool = False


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


def _symbol_response(symbol: CodeSymbol) -> SymbolResponse:
    return SymbolResponse(
        id=symbol.id,
        repository_id=symbol.repository_id,
        file_id=symbol.file_id,
        name=symbol.name,
        kind=symbol.kind,
        signature=symbol.signature,
        start_line=symbol.start_line,
        end_line=symbol.end_line,
    )


def _symbol_filters(
    repository_id: uuid.UUID, query: str | None, kind: str | None
) -> list[ColumnElement[bool]]:
    clauses: list[ColumnElement[bool]] = [CodeSymbol.repository_id == repository_id]
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append(CodeSymbol.name.ilike(f"%{escaped}%", escape="\\"))
    if kind:
        clauses.append(CodeSymbol.kind == kind)
    return clauses


@router.get("/repositories/{repository_id}/graph", response_model=GraphVisualizationResponse)
async def get_graph(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    node_limit: int = Query(default=500, ge=1, le=2000),
    edge_limit: int = Query(default=1000, ge=1, le=5000),
) -> GraphVisualizationResponse:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)
    total_nodes = int(
        await db.scalar(
            select(func.count())
            .select_from(CodeSymbol)
            .where(CodeSymbol.repository_id == repository_id)
        )
        or 0
    )
    total_edges = int(
        await db.scalar(
            select(func.count())
            .select_from(CodeDependency)
            .where(CodeDependency.repository_id == repository_id)
        )
        or 0
    )
    symbols = (
        await db.scalars(
            select(CodeSymbol)
            .where(CodeSymbol.repository_id == repository_id)
            .order_by(CodeSymbol.name.asc(), CodeSymbol.id.asc())
            .limit(node_limit)
        )
    ).all()
    deps = (
        await db.scalars(
            select(CodeDependency)
            .where(CodeDependency.repository_id == repository_id)
            .order_by(CodeDependency.id.asc())
            .limit(edge_limit)
        )
    ).all()
    nodes = [
        GraphNodeResponse(id=s.id, name=s.name, kind=s.kind, file_id=s.file_id) for s in symbols
    ]
    edges = [
        GraphEdgeResponse(
            source=d.source_symbol_id,
            target=d.target_symbol_id,
            target_name=d.target_name,
            type=d.dependency_type,
        )
        for d in deps
    ]
    return GraphVisualizationResponse(
        nodes=nodes,
        edges=edges,
        total_nodes=total_nodes,
        total_edges=total_edges,
        truncated=total_nodes > len(nodes) or total_edges > len(edges),
    )


@router.get("/repositories/{repository_id}/symbols", response_model=list[SymbolResponse])
async def list_symbols(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    query: str | None = Query(default=None, max_length=200),
    kind: str | None = Query(default=None, max_length=50),
    limit: int = Query(default=1000, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
) -> list[SymbolResponse]:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)
    statement = select(CodeSymbol).where(*_symbol_filters(repository_id, query, kind))
    symbols = (
        await db.scalars(
            statement.order_by(CodeSymbol.name.asc(), CodeSymbol.id.asc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    return [_symbol_response(s) for s in symbols]


@router.get(
    "/repositories/{repository_id}/symbols/paged",
    response_model=PagedResponse[SymbolResponse],
)
async def list_symbols_paged(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    query: str | None = Query(default=None, max_length=200),
    kind: str | None = Query(default=None, max_length=50),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
) -> PagedResponse[SymbolResponse]:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)
    filters = _symbol_filters(repository_id, query, kind)
    total = int(await db.scalar(select(func.count()).select_from(CodeSymbol).where(*filters)) or 0)
    pages = max(1, ceil(total / page_size))
    offset = (page - 1) * page_size
    if total == 0 or offset >= total:
        items: list[SymbolResponse] = []
    else:
        symbols = (
            await db.scalars(
                select(CodeSymbol)
                .where(*filters)
                .order_by(CodeSymbol.name.asc(), CodeSymbol.id.asc())
                .offset(offset)
                .limit(page_size)
            )
        ).all()
        items = [_symbol_response(s) for s in symbols]
    return PagedResponse[SymbolResponse](
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/repositories/{repository_id}/symbols/{symbol_id}", response_model=SymbolResponse)
async def get_symbol(
    repository_id: uuid.UUID,
    symbol_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> SymbolResponse:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)
    symbol = await db.get(CodeSymbol, symbol_id)
    if symbol is None or symbol.repository_id != repository_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symbol not found")
    return _symbol_response(symbol)


@router.get("/repositories/{repository_id}/impact/{symbol_id}", response_model=list[SymbolResponse])
async def impact_analysis(
    repository_id: uuid.UUID,
    symbol_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> list[SymbolResponse]:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)
    # downstream: symbols that depend on symbol_id
    deps = (
        await db.scalars(
            select(CodeDependency).where(
                CodeDependency.repository_id == repository_id,
                CodeDependency.target_symbol_id == symbol_id,
            )
        )
    ).all()
    source_ids = {d.source_symbol_id for d in deps if d.source_symbol_id is not None}
    if not source_ids:
        return []
    symbols = (await db.scalars(select(CodeSymbol).where(CodeSymbol.id.in_(source_ids)))).all()
    return [
        SymbolResponse(
            id=s.id,
            repository_id=s.repository_id,
            file_id=s.file_id,
            name=s.name,
            kind=s.kind,
            signature=s.signature,
            start_line=s.start_line,
            end_line=s.end_line,
        )
        for s in symbols
    ]


@router.get(
    "/repositories/{repository_id}/dependencies/{symbol_id}", response_model=list[SymbolResponse]
)
async def dependency_lookup(
    repository_id: uuid.UUID,
    symbol_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> list[SymbolResponse]:
    org_id = await _resolve_repository_org(db, repository_id)
    await _require_org_member(db, user.id, org_id)
    deps = (
        await db.scalars(
            select(CodeDependency).where(
                CodeDependency.repository_id == repository_id,
                CodeDependency.source_symbol_id == symbol_id,
            )
        )
    ).all()
    target_ids = {d.target_symbol_id for d in deps if d.target_symbol_id is not None}
    if not target_ids:
        return []
    symbols = (await db.scalars(select(CodeSymbol).where(CodeSymbol.id.in_(target_ids)))).all()
    return [
        SymbolResponse(
            id=s.id,
            repository_id=s.repository_id,
            file_id=s.file_id,
            name=s.name,
            kind=s.kind,
            signature=s.signature,
            start_line=s.start_line,
            end_line=s.end_line,
        )
        for s in symbols
    ]
