"""Security scan and finding endpoints."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.authorization import (
    require_organization_membership,
    require_repository_permission,
)
from repomind_api.db import DbSession
from repomind_api.events import emit as emit_event
from repomind_api.models import (
    CodeChunk,
    Repository,
    RepositoryFile,
    SecurityFinding,
    Workspace,
)
from repomind_api.security_scan import MAX_FINDINGS, FindingDraft, scan_chunks, severity_counts

router = APIRouter(tags=["security"])

_SCAN_BATCH_SIZE = 500


async def _scan_repository_chunks(
    db: AsyncSession, repository_id: uuid.UUID
) -> tuple[list[FindingDraft], int]:
    """Scan chunks in keyset batches so memory stays bounded on huge repositories."""
    drafts: list[FindingDraft] = []
    scanned = 0
    last_id: uuid.UUID | None = None
    while len(drafts) < MAX_FINDINGS:
        statement = (
            select(CodeChunk, RepositoryFile.path)
            .outerjoin(RepositoryFile, RepositoryFile.id == CodeChunk.file_id)
            .where(CodeChunk.repository_id == repository_id)
            .order_by(CodeChunk.id)
            .limit(_SCAN_BATCH_SIZE)
        )
        if last_id is not None:
            statement = statement.where(CodeChunk.id > last_id)
        rows = (await db.execute(statement)).all()
        if not rows:
            break
        last_id = rows[-1][0].id
        batch: list[object] = [
            SimpleNamespace(
                content=chunk.content,
                file_id=chunk.file_id,
                start_line=chunk.start_line,
                language=chunk.language,
                symbol_name=chunk.symbol_name,
                file_path=path,
            )
            for chunk, path in rows
        ]
        scanned += len(batch)
        drafts.extend(await asyncio.to_thread(scan_chunks, batch))
    return drafts[:MAX_FINDINGS], scanned


class SecurityFindingResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID
    repository_name: str | None = None
    file_id: uuid.UUID | None
    file_path: str | None
    title: str
    severity: str
    status: str
    description: str | None
    recommendation: str | None
    detected_at: datetime
    resolved_at: datetime | None


class SecurityScanResponse(BaseModel):
    repository_id: uuid.UUID
    scanned_chunks: int
    findings_created: int
    by_severity: dict[str, int]


class SecurityFindingUpdate(BaseModel):
    status: str = Field(pattern=r"^(open|resolved|dismissed)$")


def _to_response(
    finding: SecurityFinding, file_path: str | None, repo_name: str | None
) -> SecurityFindingResponse:
    return SecurityFindingResponse(
        id=finding.id,
        organization_id=finding.organization_id,
        repository_id=finding.repository_id,
        repository_name=repo_name,
        file_id=finding.file_id,
        file_path=file_path,
        title=finding.title,
        severity=finding.severity,
        status=finding.status,
        description=finding.description,
        recommendation=finding.recommendation,
        detected_at=finding.detected_at,
        resolved_at=finding.resolved_at,
    )


@router.post(
    "/repositories/{repository_id}/security-scan",
    response_model=SecurityScanResponse,
    summary="Run a deterministic security scan on indexed code",
)
async def run_security_scan(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> SecurityScanResponse:
    repository, _ = await require_repository_permission(db, user, repository_id, "write")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    previous = list(
        await db.scalars(
            select(SecurityFinding).where(SecurityFinding.repository_id == repository.id)
        )
    )
    resolved_keys = {
        (f.title, f.file_id, f.description) for f in previous if f.status == "resolved"
    }
    total_chunks = int(
        await db.scalar(
            select(func.count())
            .select_from(CodeChunk)
            .where(CodeChunk.repository_id == repository.id)
        )
        or 0
    )
    mission_id = repository.id
    await emit_event(
        mission_id,
        "repository.scan_started",
        f"Security scan started on {total_chunks} chunks",
        status="running",
        payload={"repository_id": str(repository.id)},
    )
    drafts, scanned_chunks = await _scan_repository_chunks(db, repository.id)

    await db.execute(delete(SecurityFinding).where(SecurityFinding.repository_id == repository.id))
    created = 0
    for draft in drafts:
        key = (draft.title, draft.file_id, draft.description)
        if key in resolved_keys:
            continue
        db.add(
            SecurityFinding(
                organization_id=workspace.organization_id,
                repository_id=repository.id,
                file_id=draft.file_id,
                title=draft.title,
                severity=draft.severity,
                status="open",
                description=draft.description,
                recommendation=draft.recommendation,
            )
        )
        created += 1
        await emit_event(
            mission_id,
            "finding.discovered",
            draft.title,
            status=draft.severity,
            payload={
                "severity": draft.severity,
                "file_id": str(draft.file_id) if draft.file_id else None,
            },
        )
    await db.commit()
    await emit_event(
        mission_id,
        "repository.scan_completed",
        f"Security scan completed: {created} findings",
        status="completed",
        payload={"scanned_chunks": scanned_chunks, "findings_created": created},
    )
    return SecurityScanResponse(
        repository_id=repository.id,
        scanned_chunks=scanned_chunks,
        findings_created=created,
        by_severity=severity_counts(
            [d for d in drafts if (d.title, d.file_id, d.description) not in resolved_keys]
        ),
    )


@router.get(
    "/organizations/{organization_id}/security-findings",
    response_model=list[SecurityFindingResponse],
    summary="List security findings for an organization",
)
async def list_security_findings(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    finding_status: str | None = None,
    severity: str | None = None,
    limit: int = 200,
) -> list[SecurityFindingResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [
        SecurityFinding.organization_id == organization_id,
        SecurityFinding.deleted_at.is_(None),
    ]
    if repository_id is not None:
        filters.append(SecurityFinding.repository_id == repository_id)
    if finding_status:
        filters.append(SecurityFinding.status == finding_status)
    if severity:
        filters.append(SecurityFinding.severity == severity)
    rows = (
        await db.execute(
            select(SecurityFinding, RepositoryFile.path, Repository.name)
            .join(Repository, Repository.id == SecurityFinding.repository_id)
            .outerjoin(RepositoryFile, RepositoryFile.id == SecurityFinding.file_id)
            .where(*filters)
            .order_by(SecurityFinding.detected_at.desc())
            .limit(max(1, min(limit, 500)))
        )
    ).all()
    return [_to_response(finding, file_path, repo_name) for finding, file_path, repo_name in rows]


@router.patch(
    "/security-findings/{finding_id}",
    response_model=SecurityFindingResponse,
    summary="Update a security finding status",
)
async def update_security_finding(
    finding_id: uuid.UUID,
    payload: SecurityFindingUpdate,
    user: CurrentUser,
    db: DbSession,
) -> SecurityFindingResponse:
    finding = await db.get(SecurityFinding, finding_id)
    if finding is None or finding.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    await require_organization_membership(db, user, finding.organization_id, "developer")
    finding.status = payload.status
    if payload.status == "resolved":
        finding.resolved_at = datetime.now(UTC)
    elif payload.status == "open":
        finding.resolved_at = None
    await db.commit()
    file_path = (
        await db.scalar(select(RepositoryFile.path).where(RepositoryFile.id == finding.file_id))
        if finding.file_id
        else None
    )
    repo_name = await db.scalar(
        select(Repository.name).where(Repository.id == finding.repository_id)
    )
    return _to_response(finding, file_path, repo_name)
