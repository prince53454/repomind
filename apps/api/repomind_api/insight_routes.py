"""Endpoints for debugging, repairs, agents, and analytics."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_organization_membership
from repomind_api.db import DbSession
from repomind_api.events import emit as emit_event
from repomind_api.models import (
    AgentMessage,
    AgentRun,
    AgentTask,
    BugReport,
    CodeChunk,
    CodeDependency,
    CodePatch,
    CodeSymbol,
    IngestionJob,
    Investigation,
    Repository,
    RepositoryFile,
    SecurityFinding,
    TestRun,
    UsageRecord,
    Workspace,
)
from repomind_api.retrieval_routes import _chunk_key, load_search_index

router = APIRouter(tags=["insights"])

ALLOWED_AGENTS = {"retrieval-analyst"}
EVIDENCE_MARKER = "\n\n[Retrieval evidence]"


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


async def _ensure_repository_in_org(
    db: AsyncSession, repository_id: uuid.UUID, organization_id: uuid.UUID
) -> Repository:
    repository = await db.get(Repository, repository_id)
    if repository is None or repository.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None or workspace.organization_id != organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found in organization"
        )
    return repository


class EvidenceHit(BaseModel):
    chunk_id: uuid.UUID | None = None
    file_path: str
    symbol_name: str | None
    start_line: int | None
    end_line: int | None
    score: float
    snippet: str


async def gather_evidence(
    db: AsyncSession, repository_id: uuid.UUID, query: str, limit: int = 8
) -> list[EvidenceHit]:
    searcher, id_map = await load_search_index(db, repository_id)
    try:
        results = await asyncio.to_thread(searcher.search, query, top_k=limit)
    except Exception:
        return []
    hits: list[EvidenceHit] = []
    for result in results:
        chunk = result.chunk
        lines = [line.strip() for line in chunk.content.splitlines() if line.strip()]
        hits.append(
            EvidenceHit(
                chunk_id=id_map.get(_chunk_key(chunk)),
                file_path=chunk.file_path or "",
                symbol_name=chunk.symbol_name,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                score=round(float(result.score), 4),
                snippet="\n".join(lines[:4])[:400],
            )
        )
    return hits


def format_evidence(hits: list[EvidenceHit]) -> str:
    if not hits:
        return (
            "No indexed code chunks matched this query. Evidence is insufficient to "
            "identify a cause. Ingest the repository or refine the description."
        )
    lines = [
        "Evidence from indexed code. Each item cites a path and line range. "
        "This is retrieval evidence, not a confirmed root cause."
    ]
    for index, hit in enumerate(hits, start=1):
        location = hit.file_path
        if hit.start_line:
            location += f":{hit.start_line}"
            if hit.end_line and hit.end_line != hit.start_line:
                location += f"-{hit.end_line}"
        symbol = f" {hit.symbol_name}" if hit.symbol_name else ""
        lines.append(f"{index}. {location}{symbol} (score {hit.score:.2f})")
        if hit.snippet:
            lines.append(f"   {hit.snippet.replace(chr(10), chr(10) + '   ')}")
    return "\n".join(lines)


async def _org_count(db: AsyncSession, model: Any, organization_id: uuid.UUID) -> int:
    column = model.organization_id
    value = await db.scalar(
        select(func.count()).select_from(model).where(column == organization_id)
    )
    return int(value or 0)


async def _repo_child_count(db: AsyncSession, model: Any, organization_id: uuid.UUID) -> int:
    column = model.repository_id
    statement = (
        select(func.count())
        .select_from(model)
        .join(Repository, column == Repository.id)
        .join(Workspace, Workspace.id == Repository.workspace_id)
        .where(Workspace.organization_id == organization_id)
    )
    return int(await db.scalar(statement) or 0)


async def _group_status_count(
    db: AsyncSession, model: Any, organization_id: uuid.UUID
) -> dict[str, int]:
    rows = await db.execute(
        select(model.status, func.count())
        .where(model.organization_id == organization_id)
        .group_by(model.status)
    )
    return {str(key): int(count) for key, count in rows.all()}


# ---------------------------------------------------------------------------
# Investigations (Debugging)
# ---------------------------------------------------------------------------


class InvestigationCreate(BaseModel):
    repository_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=300)
    summary: str | None = Field(default=None, max_length=5000)


class InvestigationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    summary: str | None = Field(default=None, max_length=20000)
    status: str | None = Field(
        default=None, pattern=r"^(open|investigating|investigated|resolved|closed)$"
    )


class InvestigationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    title: str
    status: str
    summary: str | None
    created_at: datetime
    updated_at: datetime


class InvestigationAnalyzeResponse(BaseModel):
    investigation: InvestigationResponse
    evidence: list[EvidenceHit]


def _investigation_response(item: Investigation) -> InvestigationResponse:
    return InvestigationResponse(
        id=item.id,
        organization_id=item.organization_id,
        repository_id=item.repository_id,
        title=item.title,
        status=item.status,
        summary=item.summary,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get(
    "/organizations/{organization_id}/investigations",
    response_model=list[InvestigationResponse],
    summary="List investigations",
)
async def list_investigations(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    investigation_status: str | None = None,
    limit: int = 100,
) -> list[InvestigationResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [
        Investigation.organization_id == organization_id,
        Investigation.deleted_at.is_(None),
    ]
    if repository_id is not None:
        filters.append(Investigation.repository_id == repository_id)
    if investigation_status:
        filters.append(Investigation.status == investigation_status)
    items = list(
        await db.scalars(
            select(Investigation)
            .where(*filters)
            .order_by(Investigation.created_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    )
    return [_investigation_response(item) for item in items]


@router.post(
    "/organizations/{organization_id}/investigations",
    response_model=InvestigationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an investigation",
)
async def create_investigation(
    organization_id: uuid.UUID,
    payload: InvestigationCreate,
    user: CurrentUser,
    db: DbSession,
) -> InvestigationResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    if payload.repository_id is not None:
        await _ensure_repository_in_org(db, payload.repository_id, organization_id)
    investigation = Investigation(
        organization_id=organization_id,
        repository_id=payload.repository_id,
        title=payload.title.strip(),
        summary=payload.summary,
        status="open",
    )
    db.add(investigation)
    await db.commit()
    await db.refresh(investigation)
    return _investigation_response(investigation)


async def _get_investigation_or_404(db: AsyncSession, investigation_id: uuid.UUID) -> Investigation:
    investigation = await db.get(Investigation, investigation_id)
    if investigation is None or investigation.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Investigation not found")
    return investigation


@router.get(
    "/investigations/{investigation_id}",
    response_model=InvestigationResponse,
    summary="Get an investigation",
)
async def get_investigation(
    investigation_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> InvestigationResponse:
    investigation = await _get_investigation_or_404(db, investigation_id)
    await require_organization_membership(db, user, investigation.organization_id, "viewer")
    return _investigation_response(investigation)


@router.patch(
    "/investigations/{investigation_id}",
    response_model=InvestigationResponse,
    summary="Update an investigation",
)
async def update_investigation(
    investigation_id: uuid.UUID,
    payload: InvestigationUpdate,
    user: CurrentUser,
    db: DbSession,
) -> InvestigationResponse:
    investigation = await _get_investigation_or_404(db, investigation_id)
    await require_organization_membership(db, user, investigation.organization_id, "developer")
    if payload.title is not None:
        investigation.title = payload.title.strip()
    if payload.summary is not None:
        investigation.summary = payload.summary
    if payload.status is not None:
        investigation.status = payload.status
    await db.commit()
    await db.refresh(investigation)
    return _investigation_response(investigation)


@router.post(
    "/investigations/{investigation_id}/analyze",
    response_model=InvestigationAnalyzeResponse,
    summary="Collect cited retrieval evidence for an investigation",
)
async def analyze_investigation(
    investigation_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> InvestigationAnalyzeResponse:
    investigation = await _get_investigation_or_404(db, investigation_id)
    await require_organization_membership(db, user, investigation.organization_id, "developer")
    if investigation.repository_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Link the investigation to an ingested repository before analysis.",
        )
    await _ensure_repository_in_org(db, investigation.repository_id, investigation.organization_id)
    base_summary = (investigation.summary or "").split(EVIDENCE_MARKER, 1)[0]
    query = f"{investigation.title}\n{base_summary}".strip()
    hits = await gather_evidence(db, investigation.repository_id, query, limit=8)
    investigation.summary = f"{base_summary}{EVIDENCE_MARKER}\n{format_evidence(hits)}".strip()
    investigation.status = "investigated"
    await db.commit()
    await db.refresh(investigation)
    return InvestigationAnalyzeResponse(
        investigation=_investigation_response(investigation), evidence=hits
    )


# ---------------------------------------------------------------------------
# Bug reports and patches (Repairs)
# ---------------------------------------------------------------------------


class BugReportCreate(BaseModel):
    repository_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    severity: str = Field(default="medium", pattern=r"^(low|medium|high|critical)$")


class BugReportUpdate(BaseModel):
    status: str | None = Field(default=None, pattern=r"^(open|in_progress|resolved|closed)$")
    severity: str | None = Field(default=None, pattern=r"^(low|medium|high|critical)$")


class BugReportResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    investigation_id: uuid.UUID | None
    title: str
    description: str | None
    severity: str
    status: str
    created_at: datetime
    updated_at: datetime


def _bug_report_response(item: BugReport) -> BugReportResponse:
    return BugReportResponse(
        id=item.id,
        organization_id=item.organization_id,
        repository_id=item.repository_id,
        investigation_id=item.investigation_id,
        title=item.title,
        description=item.description,
        severity=item.severity,
        status=item.status,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get(
    "/organizations/{organization_id}/bug-reports",
    response_model=list[BugReportResponse],
    summary="List bug reports",
)
async def list_bug_reports(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    bug_status: str | None = None,
    limit: int = 100,
) -> list[BugReportResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [BugReport.organization_id == organization_id, BugReport.deleted_at.is_(None)]
    if repository_id is not None:
        filters.append(BugReport.repository_id == repository_id)
    if bug_status:
        filters.append(BugReport.status == bug_status)
    items = list(
        await db.scalars(
            select(BugReport)
            .where(*filters)
            .order_by(BugReport.created_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    )
    return [_bug_report_response(item) for item in items]


@router.post(
    "/organizations/{organization_id}/bug-reports",
    response_model=BugReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a bug report",
)
async def create_bug_report(
    organization_id: uuid.UUID,
    payload: BugReportCreate,
    user: CurrentUser,
    db: DbSession,
) -> BugReportResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    if payload.repository_id is not None:
        await _ensure_repository_in_org(db, payload.repository_id, organization_id)
    report = BugReport(
        organization_id=organization_id,
        repository_id=payload.repository_id,
        title=payload.title.strip(),
        description=payload.description,
        severity=payload.severity,
        status="open",
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return _bug_report_response(report)


@router.patch(
    "/bug-reports/{bug_report_id}",
    response_model=BugReportResponse,
    summary="Update a bug report",
)
async def update_bug_report(
    bug_report_id: uuid.UUID,
    payload: BugReportUpdate,
    user: CurrentUser,
    db: DbSession,
) -> BugReportResponse:
    report = await db.get(BugReport, bug_report_id)
    if report is None or report.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug report not found")
    await require_organization_membership(db, user, report.organization_id, "developer")
    if payload.status is not None:
        report.status = payload.status
    if payload.severity is not None:
        report.severity = payload.severity
    await db.commit()
    await db.refresh(report)
    return _bug_report_response(report)


class PatchCreate(BaseModel):
    repository_id: uuid.UUID
    diff: str = Field(min_length=1, max_length=200000)
    bug_report_id: uuid.UUID | None = None
    investigation_id: uuid.UUID | None = None


class PatchResponse(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    repository_name: str | None = None
    bug_report_id: uuid.UUID | None
    investigation_id: uuid.UUID | None
    diff: str
    status: str
    created_at: datetime
    updated_at: datetime


def _patch_response(patch: CodePatch, repository_name: str | None = None) -> PatchResponse:
    return PatchResponse(
        id=patch.id,
        repository_id=patch.repository_id,
        repository_name=repository_name,
        bug_report_id=patch.bug_report_id,
        investigation_id=patch.investigation_id,
        diff=patch.diff,
        status=patch.status,
        created_at=patch.created_at,
        updated_at=patch.updated_at,
    )


@router.get(
    "/organizations/{organization_id}/patches",
    response_model=list[PatchResponse],
    summary="List proposed code patches",
)
async def list_patches(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    patch_status: str | None = None,
    limit: int = 100,
) -> list[PatchResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [Workspace.organization_id == organization_id, CodePatch.deleted_at.is_(None)]
    if repository_id is not None:
        filters.append(CodePatch.repository_id == repository_id)
    if patch_status:
        filters.append(CodePatch.status == patch_status)
    rows = (
        await db.execute(
            select(CodePatch, Repository.name)
            .join(Repository, Repository.id == CodePatch.repository_id)
            .join(Workspace, Workspace.id == Repository.workspace_id)
            .where(*filters)
            .order_by(CodePatch.created_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    ).all()
    return [_patch_response(patch, repo_name) for patch, repo_name in rows]


@router.post(
    "/organizations/{organization_id}/patches",
    response_model=PatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a proposed patch for review",
)
async def create_patch(
    organization_id: uuid.UUID,
    payload: PatchCreate,
    user: CurrentUser,
    db: DbSession,
) -> PatchResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    repository = await _ensure_repository_in_org(db, payload.repository_id, organization_id)
    if payload.bug_report_id is not None:
        report = await db.get(BugReport, payload.bug_report_id)
        if report is None or report.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Bug report not found"
            )
    if payload.investigation_id is not None:
        investigation = await db.get(Investigation, payload.investigation_id)
        if investigation is None or investigation.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Investigation not found"
            )
    patch = CodePatch(
        repository_id=repository.id,
        bug_report_id=payload.bug_report_id,
        investigation_id=payload.investigation_id,
        diff=payload.diff,
        status="proposed",
    )
    db.add(patch)
    await db.commit()
    await db.refresh(patch)
    return _patch_response(patch, repository.name)


@router.get("/patches/{patch_id}", response_model=PatchResponse, summary="Get a code patch")
async def get_patch(
    patch_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> PatchResponse:
    row = (
        await db.execute(
            select(CodePatch, Repository.name, Workspace.organization_id)
            .join(Repository, Repository.id == CodePatch.repository_id)
            .join(Workspace, Workspace.id == Repository.workspace_id)
            .where(CodePatch.id == patch_id)
        )
    ).first()
    if row is None or row[0].deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patch not found")
    patch, repo_name, organization_id = row
    await require_organization_membership(db, user, organization_id, "viewer")
    return _patch_response(patch, repo_name)


async def _transition_patch(
    db: AsyncSession,
    user: CurrentUser,
    patch_id: uuid.UUID,
    target_status: str,
    minimum_role: str,
) -> PatchResponse:
    row = (
        await db.execute(
            select(CodePatch, Repository.name, Workspace.organization_id)
            .join(Repository, Repository.id == CodePatch.repository_id)
            .join(Workspace, Workspace.id == Repository.workspace_id)
            .where(CodePatch.id == patch_id)
        )
    ).first()
    if row is None or row[0].deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patch not found")
    patch, repo_name, organization_id = row
    await require_organization_membership(db, user, organization_id, minimum_role)
    if patch.status in {"applied", "rolled_back"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Patch can no longer change status"
        )
    patch.status = target_status
    await db.commit()
    await db.refresh(patch)
    return _patch_response(patch, repo_name)


@router.post("/patches/{patch_id}/approve", response_model=PatchResponse)
async def approve_patch(
    patch_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> PatchResponse:
    return await _transition_patch(db, user, patch_id, "approved", "admin")


@router.post("/patches/{patch_id}/reject", response_model=PatchResponse)
async def reject_patch(
    patch_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> PatchResponse:
    return await _transition_patch(db, user, patch_id, "rejected", "developer")


# ---------------------------------------------------------------------------
# Agent runs (Agents)
# ---------------------------------------------------------------------------


class AgentRunCreate(BaseModel):
    agent_name: str = Field(default="retrieval-analyst", min_length=1, max_length=120)
    repository_id: uuid.UUID | None = None
    query: str | None = Field(default=None, max_length=4000)


class AgentTaskResponse(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    created_at: datetime
    updated_at: datetime


class AgentMessageResponse(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    created_at: datetime


class AgentRunResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    agent_name: str
    status: str
    input_summary: str | None
    output_summary: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class AgentRunDetailResponse(AgentRunResponse):
    tasks: list[AgentTaskResponse] = []
    messages: list[AgentMessageResponse] = []


def _run_response(run: AgentRun) -> AgentRunResponse:
    return AgentRunResponse(
        id=run.id,
        organization_id=run.organization_id,
        repository_id=run.repository_id,
        agent_name=run.agent_name,
        status=run.status,
        input_summary=run.input_summary,
        output_summary=run.output_summary,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
    )


async def _run_detail(db: AsyncSession, run: AgentRun) -> AgentRunDetailResponse:
    tasks = list(
        await db.scalars(
            select(AgentTask).where(AgentTask.run_id == run.id).order_by(AgentTask.created_at.asc())
        )
    )
    messages = list(
        await db.scalars(
            select(AgentMessage)
            .where(AgentMessage.run_id == run.id)
            .order_by(AgentMessage.created_at.asc())
        )
    )
    return AgentRunDetailResponse(
        **_run_response(run).model_dump(),
        tasks=[
            AgentTaskResponse(
                id=task.id,
                title=task.title,
                status=task.status,
                created_at=task.created_at,
                updated_at=task.updated_at,
            )
            for task in tasks
        ],
        messages=[
            AgentMessageResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in messages
        ],
    )


@router.get(
    "/organizations/{organization_id}/agent-runs",
    response_model=list[AgentRunResponse],
    summary="List agent runs",
)
async def list_agent_runs(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[AgentRunResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [AgentRun.organization_id == organization_id, AgentRun.deleted_at.is_(None)]
    if repository_id is not None:
        filters.append(AgentRun.repository_id == repository_id)
    runs = list(
        await db.scalars(
            select(AgentRun)
            .where(*filters)
            .order_by(AgentRun.created_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    )
    return [_run_response(run) for run in runs]


@router.post(
    "/organizations/{organization_id}/agent-runs",
    response_model=AgentRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an agent run. The retrieval analyst answers from indexed evidence.",
)
async def create_agent_run(
    organization_id: uuid.UUID,
    payload: AgentRunCreate,
    user: CurrentUser,
    db: DbSession,
) -> AgentRunDetailResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    if payload.agent_name not in ALLOWED_AGENTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown agent. Available agents: {', '.join(sorted(ALLOWED_AGENTS))}",
        )
    repository: Repository | None = None
    if payload.repository_id is not None:
        repository = await _ensure_repository_in_org(db, payload.repository_id, organization_id)
    query = (payload.query or "").strip()
    now = datetime.now(UTC)
    run = AgentRun(
        organization_id=organization_id,
        repository_id=repository.id if repository else None,
        agent_name=payload.agent_name,
        status="queued",
        input_summary=query or None,
    )
    db.add(run)
    await db.flush()
    mission_id = repository.id if repository is not None else run.id
    await emit_event(
        mission_id,
        "agent.activated",
        f"Agent {payload.agent_name} activated",
        agent_id=payload.agent_name,
        status="running",
        payload={"run_id": str(run.id)},
    )

    if repository is not None and query:
        run.status = "running"
        run.started_at = now
        db.add(AgentTask(run_id=run.id, title="Retrieve relevant code", status="completed"))
        db.add(AgentMessage(run_id=run.id, role="user", content=query))
        hits = await gather_evidence(db, repository.id, query, limit=8)
        evidence_text = format_evidence(hits)
        db.add(AgentMessage(run_id=run.id, role="assistant", content=evidence_text))
        run.output_summary = (
            f"{len(hits)} indexed code matches cited for: {query[:200]}"
            if hits
            else "No matching indexed code chunks. Evidence is insufficient."
        )
        run.status = "completed"
        run.finished_at = datetime.now(UTC)
        await emit_event(
            mission_id,
            "agent.completed",
            "Agent run completed",
            agent_id=payload.agent_name,
            status="completed",
            payload={"run_id": str(run.id), "matches": len(hits) if "hits" in locals() else 0},
        )
    await db.commit()
    await db.refresh(run)
    return await _run_detail(db, run)


@router.get(
    "/agent-runs/{run_id}",
    response_model=AgentRunDetailResponse,
    summary="Get an agent run with tasks and messages",
)
async def get_agent_run(
    run_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> AgentRunDetailResponse:
    run = await db.get(AgentRun, run_id)
    if run is None or run.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent run not found")
    await require_organization_membership(db, user, run.organization_id, "viewer")
    return await _run_detail(db, run)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


class UsageSummary(BaseModel):
    resource_type: str
    unit: str
    total: float


class AnalyticsResponse(BaseModel):
    organization_id: uuid.UUID
    workspaces: int
    members: int
    repositories: int
    files: int
    symbols: int
    dependencies: int
    chunks: int
    ingestion_jobs: dict[str, int]
    investigations: int
    bug_reports: int
    code_patches: int
    agent_runs: int
    security_findings: dict[str, int]
    test_runs: dict[str, int]
    usage: list[UsageSummary]


@router.get(
    "/organizations/{organization_id}/analytics",
    response_model=AnalyticsResponse,
    summary="Aggregate workspace analytics from stored data",
)
async def organization_analytics(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> AnalyticsResponse:
    await require_organization_membership(db, user, organization_id, "viewer")
    workspaces = int(
        await db.scalar(
            select(func.count())
            .select_from(Workspace)
            .where(Workspace.organization_id == organization_id)
        )
        or 0
    )
    from repomind_api.models import OrganizationMembership

    members = int(
        await db.scalar(
            select(func.count())
            .select_from(OrganizationMembership)
            .where(OrganizationMembership.organization_id == organization_id)
        )
        or 0
    )
    repositories = int(
        await db.scalar(
            select(func.count())
            .select_from(Repository)
            .join(Workspace, Workspace.id == Repository.workspace_id)
            .where(Workspace.organization_id == organization_id, Repository.deleted_at.is_(None))
        )
        or 0
    )
    usage_rows = await db.execute(
        select(UsageRecord.resource_type, UsageRecord.unit, func.sum(UsageRecord.quantity))
        .where(UsageRecord.organization_id == organization_id)
        .group_by(UsageRecord.resource_type, UsageRecord.unit)
        .order_by(func.sum(UsageRecord.quantity).desc())
    )
    usage = [
        UsageSummary(resource_type=str(resource), unit=str(unit), total=float(total or 0))
        for resource, unit, total in usage_rows.all()
    ]
    ingestion_rows = await db.execute(
        select(IngestionJob.status, func.count())
        .where(IngestionJob.organization_id == organization_id)
        .group_by(IngestionJob.status)
    )
    return AnalyticsResponse(
        organization_id=organization_id,
        workspaces=workspaces,
        members=members,
        repositories=repositories,
        files=await _repo_child_count(db, RepositoryFile, organization_id),
        symbols=await _repo_child_count(db, CodeSymbol, organization_id),
        dependencies=await _repo_child_count(db, CodeDependency, organization_id),
        chunks=await _repo_child_count(db, CodeChunk, organization_id),
        ingestion_jobs={str(key): int(count) for key, count in ingestion_rows.all()},
        investigations=await _org_count(db, Investigation, organization_id),
        bug_reports=await _org_count(db, BugReport, organization_id),
        code_patches=await _repo_child_count(db, CodePatch, organization_id),
        agent_runs=await _org_count(db, AgentRun, organization_id),
        security_findings=await _group_status_count(db, SecurityFinding, organization_id),
        test_runs=await _group_status_count(db, TestRun, organization_id),
        usage=usage,
    )
