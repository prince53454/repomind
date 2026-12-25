"""Mission control and approval endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_organization_membership
from repomind_api.db import DbSession
from repomind_api.events import emit as emit_event
from repomind_api.models import ApprovalRequest, Mission, MissionAuditLog, Repository

router = APIRouter(tags=["missions"])

MISSION_STATUSES = {
    "created",
    "queued",
    "planning",
    "executing",
    "waiting_approval",
    "verifying",
    "completed",
    "failed",
    "cancelled",
}


class MissionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    repository_id: uuid.UUID | None = None
    current_stage: str | None = Field(default=None, max_length=120)


class MissionResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    title: str
    status: str
    current_stage: str | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    cancelled_at: datetime | None
    retry_count: int


class MissionDetailResponse(MissionResponse):
    audit_logs: list[dict[str, Any]] = []


class ApprovalCreate(BaseModel):
    mission_id: uuid.UUID | None = None
    repository_id: uuid.UUID | None = None
    action_type: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    reason: str | None = None
    files_affected: list[str] | None = None
    diff_or_command: str | None = None
    risks: str | None = None
    expected_result: str | None = None


class ApprovalResponse(BaseModel):
    id: uuid.UUID
    mission_id: uuid.UUID | None
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    action_type: str
    title: str
    description: str | None
    reason: str | None
    files_affected: list[str] | None
    diff_or_command: str | None
    risks: str | None
    expected_result: str | None
    status: str
    requested_at: datetime
    decided_at: datetime | None
    decided_by: uuid.UUID | None
    decision_reason: str | None


def _mission_response(mission: Mission) -> MissionResponse:
    return MissionResponse(
        id=mission.id,
        organization_id=mission.organization_id,
        repository_id=mission.repository_id,
        title=mission.title,
        status=mission.status,
        current_stage=mission.current_stage,
        created_at=mission.created_at,
        updated_at=mission.updated_at,
        started_at=mission.started_at,
        finished_at=mission.finished_at,
        cancelled_at=mission.cancelled_at,
        retry_count=mission.retry_count,
    )


def _approval_response(approval: ApprovalRequest) -> ApprovalResponse:
    return ApprovalResponse(
        id=approval.id,
        mission_id=approval.mission_id,
        organization_id=approval.organization_id,
        repository_id=approval.repository_id,
        action_type=approval.action_type,
        title=approval.title,
        description=approval.description,
        reason=approval.reason,
        files_affected=approval.files_affected,
        diff_or_command=approval.diff_or_command,
        risks=approval.risks,
        expected_result=approval.expected_result,
        status=approval.status,
        requested_at=approval.requested_at,
        decided_at=approval.decided_at,
        decided_by=approval.decided_by,
        decision_reason=approval.decision_reason,
    )


async def _audit(
    db: AsyncSession,
    mission: Mission,
    user_id: uuid.UUID | None,
    action: str,
    detail: str | None = None,
) -> None:
    db.add(
        MissionAuditLog(
            mission_id=mission.id,
            organization_id=mission.organization_id,
            actor_user_id=user_id,
            action=action,
            detail=detail,
        )
    )
    await db.flush()


@router.post(
    "/organizations/{organization_id}/missions",
    response_model=MissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_mission(
    organization_id: uuid.UUID,
    payload: MissionCreate,
    user: CurrentUser,
    db: DbSession,
) -> MissionResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    if payload.repository_id is not None:
        repository = await db.get(Repository, payload.repository_id)
        if repository is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found"
            )
        from repomind_api.models import Workspace

        workspace = await db.get(Workspace, repository.workspace_id)
        if workspace is None or workspace.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found"
            )
    mission = Mission(
        organization_id=organization_id,
        repository_id=payload.repository_id,
        title=payload.title.strip(),
        status="created",
        current_stage=payload.current_stage,
        created_by=user.id,
    )
    db.add(mission)
    await db.flush()
    await _audit(db, mission, user.id, "created", payload.title.strip())
    await db.commit()
    await db.refresh(mission)
    await emit_event(
        mission.repository_id or mission.id,
        "mission.created",
        f"Mission created: {mission.title}",
        status="created",
        payload={"mission_id": str(mission.id)},
    )
    return _mission_response(mission)


@router.get("/organizations/{organization_id}/missions", response_model=list[MissionResponse])
async def list_missions(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    mission_status: str | None = None,
    limit: int = 50,
) -> list[MissionResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [Mission.organization_id == organization_id]
    if repository_id is not None:
        filters.append(Mission.repository_id == repository_id)
    if mission_status is not None:
        filters.append(Mission.status == mission_status)
    missions = list(
        await db.scalars(
            select(Mission)
            .where(*filters)
            .order_by(Mission.created_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    )
    return [_mission_response(m) for m in missions]


@router.get("/missions/{mission_id}", response_model=MissionDetailResponse)
async def get_mission(
    mission_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> MissionDetailResponse:
    mission = await db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission not found")
    await require_organization_membership(db, user, mission.organization_id, "viewer")
    logs = list(
        await db.scalars(
            select(MissionAuditLog)
            .where(MissionAuditLog.mission_id == mission.id)
            .order_by(MissionAuditLog.created_at.asc())
        )
    )
    response = MissionDetailResponse(**_mission_response(mission).model_dump())
    response.audit_logs = [
        {
            "id": str(log.id),
            "action": log.action,
            "detail": log.detail,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
    return response


async def _transition_mission(
    db: AsyncSession,
    user: CurrentUser,
    mission_id: uuid.UUID,
    new_status: str,
    action: str,
    detail: str | None = None,
) -> Mission:
    mission = await db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission not found")
    await require_organization_membership(db, user, mission.organization_id, "developer")
    if mission.status in {"completed", "failed", "cancelled"} and new_status not in {"queued"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Mission cannot change state"
        )
    mission.status = new_status
    mission.updated_at = datetime.now(UTC)
    if new_status == "executing" and mission.started_at is None:
        mission.started_at = datetime.now(UTC)
    if new_status in {"completed", "failed", "cancelled"}:
        mission.finished_at = datetime.now(UTC)
    if new_status == "cancelled":
        mission.cancelled_at = datetime.now(UTC)
    await _audit(db, mission, user.id, action, detail)
    await db.commit()
    await db.refresh(mission)
    event_type = (
        f"mission.{new_status.replace('waiting_approval', 'paused')}"
        if new_status != "waiting_approval"
        else "approval.required"
    )
    await emit_event(
        mission.repository_id or mission.id,
        event_type,
        f"Mission {new_status}: {mission.title}",
        status=new_status,
        payload={"mission_id": str(mission.id)},
    )
    return mission


@router.post("/missions/{mission_id}/pause", response_model=MissionResponse)
async def pause_mission(mission_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MissionResponse:
    mission = await _transition_mission(
        db, user, mission_id, "waiting_approval", "paused", "Paused by user"
    )
    return _mission_response(mission)


@router.post("/missions/{mission_id}/resume", response_model=MissionResponse)
async def resume_mission(
    mission_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> MissionResponse:
    mission = await _transition_mission(
        db, user, mission_id, "executing", "resumed", "Resumed by user"
    )
    return _mission_response(mission)


@router.post("/missions/{mission_id}/cancel", response_model=MissionResponse)
async def cancel_mission(
    mission_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> MissionResponse:
    mission = await _transition_mission(
        db, user, mission_id, "cancelled", "cancelled", "Cancelled by user"
    )
    return _mission_response(mission)


@router.post("/missions/{mission_id}/retry", response_model=MissionResponse)
async def retry_mission(mission_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MissionResponse:
    mission = await db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission not found")
    await require_organization_membership(db, user, mission.organization_id, "developer")
    mission.status = "queued"
    mission.retry_count += 1
    mission.finished_at = None
    mission.cancelled_at = None
    mission.updated_at = datetime.now(UTC)
    await _audit(db, mission, user.id, "retried", f"Retry {mission.retry_count}")
    await db.commit()
    await db.refresh(mission)
    await emit_event(
        mission.repository_id or mission.id,
        "mission.resumed",
        f"Mission retried: {mission.title}",
        status="queued",
        payload={"mission_id": str(mission.id)},
    )
    return _mission_response(mission)


@router.post(
    "/organizations/{organization_id}/approvals",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_approval(
    organization_id: uuid.UUID,
    payload: ApprovalCreate,
    user: CurrentUser,
    db: DbSession,
) -> ApprovalResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    mission = None
    if payload.mission_id is not None:
        mission = await db.get(Mission, payload.mission_id)
        if mission is None or mission.organization_id != organization_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission not found")
    approval = ApprovalRequest(
        mission_id=payload.mission_id,
        organization_id=organization_id,
        repository_id=payload.repository_id,
        action_type=payload.action_type,
        title=payload.title,
        description=payload.description,
        reason=payload.reason,
        files_affected=payload.files_affected,
        diff_or_command=payload.diff_or_command,
        risks=payload.risks,
        expected_result=payload.expected_result,
        status="pending",
    )
    db.add(approval)
    await db.flush()
    if mission is not None:
        mission.status = "waiting_approval"
        mission.updated_at = datetime.now(UTC)
        await _audit(db, mission, user.id, "approval_requested", payload.title)
    await db.commit()
    await db.refresh(approval)
    await emit_event(
        (payload.repository_id or organization_id),
        "approval.required",
        f"Approval required: {payload.title}",
        status="waiting_approval",
        payload={"approval_id": str(approval.id), "action_type": payload.action_type},
    )
    return _approval_response(approval)


@router.get(
    "/organizations/{organization_id}/approvals",
    response_model=list[ApprovalResponse],
)
async def list_approvals(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    approval_status: str | None = None,
    mission_id: uuid.UUID | None = None,
) -> list[ApprovalResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [ApprovalRequest.organization_id == organization_id]
    if approval_status is not None:
        filters.append(ApprovalRequest.status == approval_status)
    if mission_id is not None:
        filters.append(ApprovalRequest.mission_id == mission_id)
    approvals = list(
        await db.scalars(
            select(ApprovalRequest)
            .where(*filters)
            .order_by(ApprovalRequest.requested_at.desc())
            .limit(200)
        )
    )
    return [_approval_response(a) for a in approvals]


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_approval(
    approval_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    reason: str | None = None,
) -> ApprovalResponse:
    approval = await db.get(ApprovalRequest, approval_id)
    if approval is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")
    await require_organization_membership(db, user, approval.organization_id, "admin")
    if approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Approval already decided")
    approval.status = "approved"
    approval.decided_at = datetime.now(UTC)
    approval.decided_by = user.id
    approval.decision_reason = reason
    if approval.mission_id is not None:
        mission = await db.get(Mission, approval.mission_id)
        if mission is not None:
            mission.status = "executing"
            mission.updated_at = datetime.now(UTC)
            await _audit(db, mission, user.id, "approval_granted", approval.title)
    await db.commit()
    await db.refresh(approval)
    await emit_event(
        approval.repository_id or approval.organization_id,
        "approval.granted",
        f"Approval granted: {approval.title}",
        status="approved",
        payload={"approval_id": str(approval.id)},
    )
    return _approval_response(approval)


@router.post("/approvals/{approval_id}/deny", response_model=ApprovalResponse)
async def deny_approval(
    approval_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    reason: str | None = None,
) -> ApprovalResponse:
    approval = await db.get(ApprovalRequest, approval_id)
    if approval is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")
    await require_organization_membership(db, user, approval.organization_id, "developer")
    if approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Approval already decided")
    approval.status = "denied"
    approval.decided_at = datetime.now(UTC)
    approval.decided_by = user.id
    approval.decision_reason = reason
    if approval.mission_id is not None:
        mission = await db.get(Mission, approval.mission_id)
        if mission is not None:
            mission.status = "cancelled"
            mission.updated_at = datetime.now(UTC)
            mission.cancelled_at = datetime.now(UTC)
            await _audit(db, mission, user.id, "approval_denied", approval.title)
    await db.commit()
    await db.refresh(approval)
    await emit_event(
        approval.repository_id or approval.organization_id,
        "approval.denied",
        f"Approval denied: {approval.title}",
        status="denied",
        payload={"approval_id": str(approval.id)},
    )
    return _approval_response(approval)


@router.get("/missions/{mission_id}/approvals", response_model=list[ApprovalResponse])
async def mission_approvals(
    mission_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> list[ApprovalResponse]:
    mission = await db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission not found")
    await require_organization_membership(db, user, mission.organization_id, "viewer")
    approvals = list(
        await db.scalars(
            select(ApprovalRequest)
            .where(ApprovalRequest.mission_id == mission_id)
            .order_by(ApprovalRequest.requested_at.desc())
        )
    )
    return [_approval_response(a) for a in approvals]


@router.post("/missions/{mission_id}/complete", response_model=MissionResponse)
async def complete_mission(
    mission_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> MissionResponse:
    mission = await _transition_mission(db, user, mission_id, "completed", "completed", "Completed")
    return _mission_response(mission)


@router.post("/missions/{mission_id}/fail", response_model=MissionResponse)
async def fail_mission(mission_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MissionResponse:
    mission = await _transition_mission(db, user, mission_id, "failed", "failed", "Failed")
    return _mission_response(mission)
