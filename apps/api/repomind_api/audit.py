"""Audit log helpers."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.models import AuditLog


async def record_audit(
    session: AsyncSession,
    *,
    actor_user_id: uuid.UUID | None,
    organization_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str,
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    session.add(
        AuditLog(
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            metadata_json=metadata or {},
            ip_address=ip_address,
        )
    )
    await session.flush()
