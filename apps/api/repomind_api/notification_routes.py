"""Notification endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_organization_membership
from repomind_api.db import DbSession
from repomind_api.models import Notification

router = APIRouter(tags=["notifications"])

SEVERITIES = {"info", "warning", "error", "critical"}


class NotificationCreate(BaseModel):
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None = None
    mission_id: uuid.UUID | None = None
    event_type: str | None = None
    severity: str = Field(default="info")
    title: str = Field(min_length=1, max_length=300)
    message: str = Field(min_length=1)
    source_event: str | None = None
    suggested_action: str | None = None


class NotificationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    mission_id: uuid.UUID | None
    event_type: str | None
    severity: str
    title: str
    message: str
    source_event: str | None
    suggested_action: str | None
    is_read: bool
    created_at: datetime
    read_at: datetime | None


def _response(n: Notification) -> NotificationResponse:
    return NotificationResponse(
        id=n.id,
        organization_id=n.organization_id,
        repository_id=n.repository_id,
        mission_id=n.mission_id,
        event_type=n.event_type,
        severity=n.severity,
        title=n.title,
        message=n.message,
        source_event=n.source_event,
        suggested_action=n.suggested_action,
        is_read=n.is_read,
        created_at=n.created_at,
        read_at=n.read_at,
    )


@router.post(
    "/organizations/{organization_id}/notifications",
    response_model=NotificationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_notification(
    organization_id: uuid.UUID,
    payload: NotificationCreate,
    user: CurrentUser,
    db: DbSession,
) -> NotificationResponse:
    await require_organization_membership(db, user, organization_id, "developer")
    if payload.severity not in SEVERITIES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid severity")
    notification = Notification(
        organization_id=organization_id,
        user_id=None,
        repository_id=payload.repository_id,
        mission_id=payload.mission_id,
        event_type=payload.event_type,
        severity=payload.severity,
        title=payload.title,
        message=payload.message,
        source_event=payload.source_event,
        suggested_action=payload.suggested_action,
    )
    db.add(notification)
    await db.commit()
    await db.refresh(notification)
    return _response(notification)


@router.get(
    "/organizations/{organization_id}/notifications",
    response_model=list[NotificationResponse],
)
async def list_notifications(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    severity: str | None = None,
    is_read: bool | None = None,
    limit: int = 50,
) -> list[NotificationResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [Notification.organization_id == organization_id]
    if severity is not None:
        filters.append(Notification.severity == severity)
    if is_read is not None:
        filters.append(Notification.is_read == is_read)
    rows = list(
        await db.scalars(
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    )
    return [_response(n) for n in rows]


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
async def mark_read(
    notification_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> NotificationResponse:
    notification = await db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    await require_organization_membership(db, user, notification.organization_id, "viewer")
    notification.is_read = True
    notification.read_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(notification)
    return _response(notification)


@router.post("/organizations/{organization_id}/notifications/read-all")
async def mark_all_read(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> dict[str, int]:
    await require_organization_membership(db, user, organization_id, "viewer")
    result = await db.execute(
        update(Notification)
        .where(Notification.organization_id == organization_id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=datetime.now(UTC))
    )
    await db.commit()
    return {"updated": int(getattr(result, "rowcount", 0) or 0)}
