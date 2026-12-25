"""Authorization helpers for RepoMind role-based access control."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser, get_current_user
from repomind_api.db import DbSession
from repomind_api.models import (
    OrganizationMembership,
    Repository,
    RepositoryPermission,
    User,
    Workspace,
)

PERMISSION_RANK = {"read": 0, "write": 1, "admin": 2}

ROLE_RANK = {"viewer": 0, "developer": 1, "admin": 2, "owner": 3}


async def get_membership(
    db: DbSession, organization_id: object, user_id: object
) -> OrganizationMembership | None:
    from uuid import UUID

    org_uuid = organization_id if isinstance(organization_id, UUID) else UUID(str(organization_id))
    user_uuid = user_id if isinstance(user_id, UUID) else UUID(str(user_id))
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == org_uuid,
            OrganizationMembership.user_id == user_uuid,
        )
    )
    return result.scalar_one_or_none()


async def require_organization_membership(
    db: AsyncSession,
    user: User,
    organization_id: object,
    minimum_role: str = "viewer",
) -> OrganizationMembership:
    """Return the user's membership or raise 403 when the role is too low."""
    membership = await get_membership(db, organization_id, user.id)
    required = ROLE_RANK.get(minimum_role, 0)
    if membership is None or ROLE_RANK.get(membership.role, -1) < required:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient organization role"
        )
    return membership


async def require_repository_permission(
    db: AsyncSession,
    user: User,
    repository_id: object,
    minimum_permission: str = "read",
) -> tuple[Repository, str]:
    """Resolve repository access using explicit grants, then organization role."""
    from uuid import UUID

    repo_uuid = repository_id if isinstance(repository_id, UUID) else UUID(str(repository_id))
    repository = await db.get(Repository, repo_uuid)
    if repository is None or repository.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    explicit = await db.scalar(
        select(RepositoryPermission).where(
            RepositoryPermission.repository_id == repository.id,
            RepositoryPermission.user_id == user.id,
        )
    )
    if explicit is not None:
        level = str(explicit.permission)
    else:
        membership = await get_membership(db, workspace.organization_id, user.id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Repository access denied"
            )
        if membership.role in {"owner", "admin"}:
            level = "admin"
        elif membership.role == "developer":
            level = "write"
        else:
            level = "read"
    if PERMISSION_RANK.get(level, -1) < PERMISSION_RANK.get(minimum_permission, 0):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient repository permission"
        )
    return repository, level


def require_organization_role(minimum_role: str) -> Callable[..., object]:
    """FastAPI dependency factory enforcing a minimum organization role."""

    async def dependency(
        organization_id: str,
        db: DbSession,
        user: Annotated[CurrentUser, Depends(get_current_user)],
    ) -> CurrentUser:
        membership = await get_membership(db, organization_id, user.id)
        required = ROLE_RANK.get(minimum_role, 0)
        if membership is None or ROLE_RANK.get(membership.role, -1) < required:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient organization role"
            )
        return user

    return dependency
