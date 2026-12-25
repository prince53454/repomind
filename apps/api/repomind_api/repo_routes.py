"""Repository overview and file browsing endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from math import ceil
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_repository_permission
from repomind_api.db import DbSession
from repomind_api.ingestion import IngestionConfig, redact_url
from repomind_api.models import (
    CodeChunk,
    CodeDependency,
    CodeSymbol,
    IngestionJob,
    Organization,
    RepositoryCommit,
    RepositoryFile,
    Workspace,
)
from repomind_api.schemas import PagedResponse

router = APIRouter(tags=["repositories"])


class JobSummary(BaseModel):
    id: uuid.UUID
    branch: str
    status: str
    commit_sha: str | None
    file_count: int
    error_message: str | None
    attempt: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class CommitSummary(BaseModel):
    sha: str
    message: str | None
    author_name: str | None
    committed_at: datetime | None


class TopFile(BaseModel):
    id: uuid.UUID
    path: str
    language: str | None
    size_bytes: int | None
    symbol_count: int


class FileSummary(BaseModel):
    id: uuid.UUID
    path: str
    language: str | None
    size_bytes: int | None
    symbol_count: int


class RepositoryOverviewResponse(BaseModel):
    id: uuid.UUID
    name: str
    default_branch: str
    clone_url: str | None
    workspace_id: uuid.UUID
    workspace_name: str
    organization_id: uuid.UUID
    organization_name: str
    created_at: datetime
    files: int
    symbols: int
    dependencies: int
    chunks: int
    commits: int
    languages: dict[str, int]
    symbol_kinds: dict[str, int]
    dependency_types: dict[str, int]
    latest_job: JobSummary | None
    jobs: list[JobSummary]
    recent_commits: list[CommitSummary]
    top_files: list[TopFile]


def _job_summary(job: IngestionJob) -> JobSummary:
    return JobSummary(
        id=job.id,
        branch=job.branch,
        status=job.status,
        commit_sha=job.commit_sha,
        file_count=job.file_count,
        error_message=job.error_message,
        attempt=job.attempt,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


async def _count(db: AsyncSession, model: Any, repository_id: uuid.UUID) -> int:
    value = await db.scalar(
        select(func.count()).select_from(model).where(model.repository_id == repository_id)
    )
    return int(value or 0)


@router.get("/repositories/{repository_id}/overview", response_model=RepositoryOverviewResponse)
async def repository_overview(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> RepositoryOverviewResponse:
    repository, _ = await require_repository_permission(db, user, repository_id, "read")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    organization = await db.get(Organization, workspace.organization_id)

    language_rows = await db.execute(
        select(RepositoryFile.language, func.count())
        .where(RepositoryFile.repository_id == repository.id)
        .group_by(RepositoryFile.language)
        .order_by(func.count().desc())
    )
    languages = {
        str(lang) if lang else "unknown": int(count) for lang, count in language_rows.all()
    }

    kind_rows = await db.execute(
        select(CodeSymbol.kind, func.count())
        .where(CodeSymbol.repository_id == repository.id)
        .group_by(CodeSymbol.kind)
        .order_by(func.count().desc())
    )
    symbol_kinds = {str(kind): int(count) for kind, count in kind_rows.all()}

    dep_rows = await db.execute(
        select(CodeDependency.dependency_type, func.count())
        .where(CodeDependency.repository_id == repository.id)
        .group_by(CodeDependency.dependency_type)
        .order_by(func.count().desc())
    )
    dependency_types = {str(kind): int(count) for kind, count in dep_rows.all()}

    jobs = list(
        await db.scalars(
            select(IngestionJob)
            .where(IngestionJob.repository_id == repository.id)
            .order_by(IngestionJob.created_at.desc())
            .limit(10)
        )
    )
    clone_url_row = await db.scalar(
        select(IngestionJob.clone_url)
        .where(IngestionJob.repository_id == repository.id, IngestionJob.clone_url.is_not(None))
        .order_by(IngestionJob.created_at.desc())
        .limit(1)
    )
    commits = list(
        await db.scalars(
            select(RepositoryCommit)
            .where(RepositoryCommit.repository_id == repository.id)
            .order_by(RepositoryCommit.committed_at.desc().nullslast())
            .limit(10)
        )
    )
    file_rows = await db.execute(
        select(RepositoryFile, func.count(CodeSymbol.id).label("symbol_count"))
        .outerjoin(CodeSymbol, CodeSymbol.file_id == RepositoryFile.id)
        .where(RepositoryFile.repository_id == repository.id)
        .group_by(RepositoryFile.id)
        .order_by(func.count(CodeSymbol.id).desc(), RepositoryFile.path.asc())
        .limit(12)
    )
    top_files = [
        TopFile(
            id=file_row.id,
            path=file_row.path,
            language=file_row.language,
            size_bytes=file_row.size_bytes,
            symbol_count=int(symbol_count or 0),
        )
        for file_row, symbol_count in file_rows.all()
    ]

    return RepositoryOverviewResponse(
        id=repository.id,
        name=repository.name,
        default_branch=repository.default_branch,
        clone_url=redact_url(clone_url_row) if clone_url_row else None,
        workspace_id=workspace.id,
        workspace_name=workspace.name,
        organization_id=workspace.organization_id,
        organization_name=organization.name if organization else "",
        created_at=repository.created_at,
        files=await _count(db, RepositoryFile, repository.id),
        symbols=await _count(db, CodeSymbol, repository.id),
        dependencies=await _count(db, CodeDependency, repository.id),
        chunks=await _count(db, CodeChunk, repository.id),
        commits=await _count(db, RepositoryCommit, repository.id),
        languages=languages,
        symbol_kinds=symbol_kinds,
        dependency_types=dependency_types,
        latest_job=_job_summary(jobs[0]) if jobs else None,
        jobs=[_job_summary(job) for job in jobs],
        recent_commits=[
            CommitSummary(
                sha=commit.sha,
                message=commit.message,
                author_name=commit.author_name,
                committed_at=commit.committed_at,
            )
            for commit in commits
        ],
        top_files=top_files,
    )


@router.get("/repositories/{repository_id}/files", response_model=PagedResponse[FileSummary])
async def repository_files(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    query: str | None = Query(default=None, max_length=500),
    language: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> PagedResponse[FileSummary]:
    repository, _ = await require_repository_permission(db, user, repository_id, "read")
    filters = [RepositoryFile.repository_id == repository.id]
    if query:
        filters.append(RepositoryFile.path.icontains(query, autoescape=True))
    if language:
        filters.append(RepositoryFile.language == language)

    total = int(
        (await db.scalar(select(func.count()).select_from(RepositoryFile).where(*filters))) or 0
    )
    files = list(
        await db.scalars(
            select(RepositoryFile)
            .where(*filters)
            .order_by(RepositoryFile.path.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    counts: dict[uuid.UUID, int] = {}
    if files:
        file_ids = [file.id for file in files]
        rows = await db.execute(
            select(CodeSymbol.file_id, func.count())
            .where(CodeSymbol.file_id.in_(file_ids))
            .group_by(CodeSymbol.file_id)
        )
        counts = {file_id: int(count) for file_id, count in rows.all() if file_id is not None}
    return PagedResponse[FileSummary](
        items=[
            FileSummary(
                id=file.id,
                path=file.path,
                language=file.language,
                size_bytes=file.size_bytes,
                symbol_count=counts.get(file.id, 0),
            )
            for file in files
        ],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


class FileContentResponse(BaseModel):
    id: uuid.UUID
    path: str
    language: str | None
    content: str
    truncated: bool = False


@router.get(
    "/repositories/{repository_id}/files/{file_id}/content",
    response_model=FileContentResponse,
    summary="Read a stored repository file",
)
async def repository_file_content(
    repository_id: uuid.UUID,
    file_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> FileContentResponse:
    repository, _ = await require_repository_permission(db, user, repository_id, "read")
    repo_file = await db.get(RepositoryFile, file_id)
    if repo_file is None or repo_file.repository_id != repository.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    path = IngestionConfig().storage_root / str(repository.id) / repo_file.path
    if not path.exists() or not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File content not available"
        )
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File content not available"
        ) from exc
    truncated = len(raw) > 200000
    content = raw[:200000]
    return FileContentResponse(
        id=repo_file.id,
        path=repo_file.path,
        language=repo_file.language,
        content=content,
        truncated=truncated,
    )
