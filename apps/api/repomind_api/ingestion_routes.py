"""HTTP endpoints for repository ingestion."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_organization_membership
from repomind_api.db import DbSession
from repomind_api.ingestion import (
    IngestionEngine,
    IngestionError,
    SafetyViolation,
    parse_push_event,
    verify_webhook_signature,
)
from repomind_api.models import IngestionJob, Repository, Workspace
from repomind_core.config import Settings, get_settings

router = APIRouter(tags=["ingestion"])


class StartIngestionRequest(BaseModel):
    clone_url: str = Field(min_length=1, max_length=1000)
    branch: str = Field(default="main", min_length=1, max_length=200)
    token: str | None = None
    background: bool = False


class IngestionJobResponse(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    organization_id: uuid.UUID
    branch: str
    commit_sha: str | None
    status: str
    file_count: int
    supported_languages: dict[str, int]
    error_message: str | None
    attempt: int
    created_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


def _to_response(job: IngestionJob) -> IngestionJobResponse:
    return IngestionJobResponse(
        id=job.id,
        repository_id=job.repository_id,
        organization_id=job.organization_id,
        branch=job.branch,
        commit_sha=job.commit_sha,
        status=job.status,
        file_count=job.file_count,
        supported_languages=job.supported_languages or {},
        error_message=job.error_message,
        attempt=job.attempt,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


async def _resolve_repository_org(db: AsyncSession, repository_id: uuid.UUID) -> uuid.UUID:
    repository = await db.get(Repository, repository_id)
    if repository is None or repository.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    return workspace.organization_id


@router.post(
    "/repositories/{repository_id}/ingestions",
    response_model=IngestionJobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start repository ingestion",
)
async def start_ingestion(
    repository_id: uuid.UUID,
    payload: StartIngestionRequest,
    db: DbSession,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> IngestionJobResponse:
    organization_id = await _resolve_repository_org(db, repository_id)
    await require_organization_membership(db, user, organization_id, "developer")

    engine = IngestionEngine(db)
    job = await engine.create_job(
        repository_id, organization_id, payload.branch, clone_url=payload.clone_url
    )
    if payload.background:
        await db.commit()
        return _to_response(job)

    await db.commit()
    try:
        await engine.run_job(job.id, clone_url=payload.clone_url, token=payload.token)
    except (IngestionError, SafetyViolation):
        await db.commit()
        refreshed = await db.get(IngestionJob, job.id)
        assert refreshed is not None
        return _to_response(refreshed)
    await db.commit()
    refreshed = await db.get(IngestionJob, job.id)
    assert refreshed is not None
    return _to_response(refreshed)


@router.get(
    "/ingestions/{job_id}",
    response_model=IngestionJobResponse,
    summary="Get ingestion job status",
)
async def get_ingestion(
    job_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
) -> IngestionJobResponse:
    job = await db.get(IngestionJob, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingestion job not found")
    await require_organization_membership(db, user, job.organization_id, "viewer")
    return _to_response(job)


@router.get(
    "/repositories/{repository_id}/ingestions",
    response_model=list[IngestionJobResponse],
    summary="List ingestion jobs for a repository",
)
async def list_ingestions(
    repository_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    limit: int = 20,
) -> list[IngestionJobResponse]:
    organization_id = await _resolve_repository_org(db, repository_id)
    await require_organization_membership(db, user, organization_id, "viewer")
    capped = max(1, min(limit, 100))
    jobs = list(
        await db.scalars(
            select(IngestionJob)
            .where(IngestionJob.repository_id == repository_id)
            .order_by(IngestionJob.created_at.desc())
            .limit(capped)
        )
    )
    return [_to_response(job) for job in jobs]


@router.post(
    "/webhooks/github",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Process a GitHub webhook",
)
async def github_webhook(
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    x_hub_signature_256: str | None = Header(default=None),
    x_github_event: str | None = Header(default=None),
) -> dict[str, str]:
    secret = getattr(settings, "github_webhook_secret", None)
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook secret not configured",
        )
    body = await request.body()
    if not verify_webhook_signature(body, x_hub_signature_256, secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON") from exc

    if x_github_event != "push":
        return {"status": "ignored"}

    parsed = parse_push_event(payload)
    repo_info = parsed.get("repository") or {}
    repo_name = str(repo_info.get("name") or "")
    full_name = str(repo_info.get("full_name") or "")
    clone_url = str(repo_info.get("clone_url") or f"https://github.com/{full_name}.git")
    branch = parsed.get("branch") or str(repo_info.get("default_branch") or "main")
    if not repo_name or not full_name:
        return {"status": "ignored"}

    repositories = list(
        await db.scalars(
            select(Repository).where(Repository.name == repo_name, Repository.deleted_at.is_(None))
        )
    )
    queued = 0
    for repository in repositories:
        workspace = await db.get(Workspace, repository.workspace_id)
        if workspace is None:
            continue
        job = IngestionJob(
            repository_id=repository.id,
            organization_id=workspace.organization_id,
            branch=branch,
            clone_url=clone_url,
            status="queued",
        )
        db.add(job)
        queued += 1
    if queued:
        await db.commit()
    return {"status": "accepted", "branch": branch, "queued": str(queued)}
