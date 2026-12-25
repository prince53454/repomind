"""Organization, workspace, repository and permission endpoints."""

from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.audit import record_audit
from repomind_api.auth import CurrentUser
from repomind_api.db import DbSession
from repomind_api.models import (
    Organization,
    OrganizationMembership,
    Repository,
    RepositoryPermission,
    User,
    Workspace,
)

router = APIRouter(tags=["organizations"])

ROLE_RANK = {"viewer": 0, "developer": 1, "admin": 2, "owner": 3}
PERMISSION_RANK = {"read": 0, "write": 1, "admin": 2}


class CreateOrganizationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")


class UpdateOrganizationRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)


class AddMemberRequest(BaseModel):
    email: str
    role: str = Field(default="viewer", pattern=r"^(viewer|developer|admin|owner)$")


class UpdateMemberRoleRequest(BaseModel):
    role: str = Field(pattern=r"^(viewer|developer|admin|owner)$")


class CreateWorkspaceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")


class CreateRepositoryRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    default_branch: str = Field(default="main", min_length=1, max_length=100)


class GrantRepositoryPermissionRequest(BaseModel):
    user_id: uuid.UUID
    permission: str = Field(pattern=r"^(read|write|admin)$")


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str


class MemberResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str


class RepositoryResponse(BaseModel):
    id: uuid.UUID
    name: str
    default_branch: str
    workspace_id: uuid.UUID


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


async def _get_membership(
    db: AsyncSession, organization_id: uuid.UUID, user_id: uuid.UUID
) -> OrganizationMembership | None:
    return await db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )


async def _require_membership(
    db: AsyncSession,
    user: User,
    organization_id: uuid.UUID,
    minimum_role: str = "viewer",
) -> OrganizationMembership:
    membership = await _get_membership(db, organization_id, user.id)
    if membership is None or ROLE_RANK[membership.role] < ROLE_RANK[minimum_role]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient organization role"
        )
    return membership


async def _get_repository(db: AsyncSession, repository_id: uuid.UUID) -> Repository:
    repository = await db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repository


async def _repository_permission_level(
    db: AsyncSession,
    user: User,
    repository: Repository,
) -> str:
    explicit = await db.scalar(
        select(RepositoryPermission).where(
            RepositoryPermission.repository_id == repository.id,
            RepositoryPermission.user_id == user.id,
        )
    )
    if explicit is not None:
        return str(explicit.permission)

    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    membership = await _get_membership(db, workspace.organization_id, user.id)
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Repository access denied"
        )
    role = membership.role
    if role in {"owner", "admin"}:
        return "admin"
    if role == "developer":
        return "write"
    return "read"


async def _require_repository_access(
    db: AsyncSession,
    user: User,
    repository_id: uuid.UUID,
    minimum_permission: str = "read",
) -> tuple[Repository, str]:
    repository = await _get_repository(db, repository_id)
    level = await _repository_permission_level(db, user, repository)
    if PERMISSION_RANK[level] < PERMISSION_RANK[minimum_permission]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient repository permission"
        )
    return repository, level


@router.post(
    "/organizations", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED
)
async def create_organization(
    payload: CreateOrganizationRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> OrganizationResponse:
    existing = await db.scalar(select(Organization).where(Organization.slug == payload.slug))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Organization slug already exists"
        )

    org = Organization(name=payload.name, slug=payload.slug, owner_id=user.id)
    db.add(org)
    await db.flush()
    db.add(OrganizationMembership(organization_id=org.id, user_id=user.id, role="owner"))
    await db.commit()

    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=org.id,
        action="organization.created",
        target_type="organization",
        target_id=str(org.id),
        metadata={"name": org.name, "slug": org.slug},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return OrganizationResponse(id=org.id, name=org.name, slug=org.slug, role="owner")


@router.get("/organizations", response_model=list[OrganizationResponse])
async def list_organizations(
    db: DbSession,
    user: CurrentUser,
    page: int = 1,
    page_size: int = 50,
) -> list[OrganizationResponse]:
    memberships = list(
        await db.scalars(
            select(OrganizationMembership)
            .where(OrganizationMembership.user_id == user.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    result: list[OrganizationResponse] = []
    for membership in memberships:
        org = await db.get(Organization, membership.organization_id)
        if org is not None:
            result.append(
                OrganizationResponse(id=org.id, name=org.name, slug=org.slug, role=membership.role)
            )
    return result


@router.get("/organizations/{organization_id}", response_model=OrganizationResponse)
async def get_organization(
    organization_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
) -> OrganizationResponse:
    membership = await _require_membership(db, user, organization_id, "viewer")
    org = await db.get(Organization, organization_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return OrganizationResponse(id=org.id, name=org.name, slug=org.slug, role=membership.role)


@router.patch("/organizations/{organization_id}", response_model=OrganizationResponse)
async def update_organization(
    organization_id: uuid.UUID,
    payload: UpdateOrganizationRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> OrganizationResponse:
    membership = await _require_membership(db, user, organization_id, "admin")
    org = await db.get(Organization, organization_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    if payload.name is not None:
        org.name = payload.name
    await db.commit()
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=org.id,
        action="organization.updated",
        target_type="organization",
        target_id=str(org.id),
        metadata={"name": org.name},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return OrganizationResponse(id=org.id, name=org.name, slug=org.slug, role=membership.role)


@router.post(
    "/organizations/{organization_id}/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_member(
    organization_id: uuid.UUID,
    payload: AddMemberRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> MemberResponse:
    await _require_membership(db, user, organization_id, "admin")

    target = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    existing = await _get_membership(db, organization_id, target.id)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already a member")

    if payload.role == "owner":
        await _require_membership(db, user, organization_id, "owner")

    membership = OrganizationMembership(
        organization_id=organization_id, user_id=target.id, role=payload.role
    )
    db.add(membership)
    await db.commit()

    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=organization_id,
        action="organization.member_added",
        target_type="user",
        target_id=str(target.id),
        metadata={"role": payload.role, "email": target.email},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return MemberResponse(user_id=target.id, email=target.email, role=payload.role)


@router.patch(
    "/organizations/{organization_id}/members/{member_user_id}", response_model=MemberResponse
)
async def update_member_role(
    organization_id: uuid.UUID,
    member_user_id: uuid.UUID,
    payload: UpdateMemberRoleRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> MemberResponse:
    await _require_membership(db, user, organization_id, "admin")

    membership = await _get_membership(db, organization_id, member_user_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")

    if payload.role == "owner":
        await _require_membership(db, user, organization_id, "owner")
    if membership.role == "owner" and payload.role != "owner":
        owners = list(
            await db.scalars(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.role == "owner",
                )
            )
        )
        if len(owners) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove the last owner"
            )

    membership.role = payload.role
    await db.commit()

    target = await db.get(User, member_user_id)
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=organization_id,
        action="organization.member_role_changed",
        target_type="user",
        target_id=str(member_user_id),
        metadata={"role": payload.role},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return MemberResponse(
        user_id=member_user_id, email=target.email if target else "", role=payload.role
    )


@router.delete(
    "/organizations/{organization_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_member(
    organization_id: uuid.UUID,
    member_user_id: uuid.UUID,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> None:
    await _require_membership(db, user, organization_id, "admin")

    membership = await _get_membership(db, organization_id, member_user_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")

    if membership.role == "owner":
        owners = list(
            await db.scalars(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.role == "owner",
                )
            )
        )
        if len(owners) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove the last owner"
            )

    await db.delete(membership)
    await db.commit()
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=organization_id,
        action="organization.member_removed",
        target_type="user",
        target_id=str(member_user_id),
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()


@router.post(
    "/organizations/{organization_id}/workspaces",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_workspace(
    organization_id: uuid.UUID,
    payload: CreateWorkspaceRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> WorkspaceResponse:
    await _require_membership(db, user, organization_id, "developer")

    existing = await db.scalar(
        select(Workspace).where(
            Workspace.organization_id == organization_id, Workspace.slug == payload.slug
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Workspace slug already exists"
        )

    workspace = Workspace(organization_id=organization_id, name=payload.name, slug=payload.slug)
    db.add(workspace)
    await db.commit()
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=organization_id,
        action="workspace.created",
        target_type="workspace",
        target_id=str(workspace.id),
        metadata={"name": workspace.name, "slug": workspace.slug},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return WorkspaceResponse(id=workspace.id, name=workspace.name, slug=workspace.slug)


@router.get("/organizations/{organization_id}/workspaces", response_model=list[WorkspaceResponse])
async def list_workspaces(
    organization_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
) -> list[WorkspaceResponse]:
    await _require_membership(db, user, organization_id, "viewer")
    workspaces = list(
        await db.scalars(select(Workspace).where(Workspace.organization_id == organization_id))
    )
    return [WorkspaceResponse(id=w.id, name=w.name, slug=w.slug) for w in workspaces]


@router.post(
    "/organizations/{organization_id}/workspaces/{workspace_id}/repositories",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_repository(
    organization_id: uuid.UUID,
    workspace_id: uuid.UUID,
    payload: CreateRepositoryRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> RepositoryResponse:
    await _require_membership(db, user, organization_id, "developer")
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None or workspace.organization_id != organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    existing = await db.scalar(
        select(Repository).where(
            Repository.workspace_id == workspace_id, Repository.name == payload.name
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Repository name already exists"
        )

    repository = Repository(
        workspace_id=workspace_id, name=payload.name, default_branch=payload.default_branch
    )
    db.add(repository)
    await db.commit()
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=organization_id,
        action="repository.created",
        target_type="repository",
        target_id=str(repository.id),
        metadata={"name": repository.name},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return RepositoryResponse(
        id=repository.id,
        name=repository.name,
        default_branch=repository.default_branch,
        workspace_id=repository.workspace_id,
    )


@router.get(
    "/organizations/{organization_id}/workspaces/{workspace_id}/repositories",
    response_model=list[RepositoryResponse],
)
async def list_repositories(
    organization_id: uuid.UUID,
    workspace_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
) -> list[RepositoryResponse]:
    await _require_membership(db, user, organization_id, "viewer")
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None or workspace.organization_id != organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    repositories = list(
        await db.scalars(select(Repository).where(Repository.workspace_id == workspace_id))
    )
    return [
        RepositoryResponse(
            id=r.id, name=r.name, default_branch=r.default_branch, workspace_id=r.workspace_id
        )
        for r in repositories
    ]


@router.get("/repositories/{repository_id}", response_model=RepositoryResponse)
async def get_repository(
    repository_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
) -> RepositoryResponse:
    repository, _ = await _require_repository_access(db, user, repository_id, "read")
    return RepositoryResponse(
        id=repository.id,
        name=repository.name,
        default_branch=repository.default_branch,
        workspace_id=repository.workspace_id,
    )


@router.put("/repositories/{repository_id}/permissions", status_code=status.HTTP_200_OK)
async def grant_repository_permission(
    repository_id: uuid.UUID,
    payload: GrantRepositoryPermissionRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> dict[str, str]:
    repository, level = await _require_repository_access(db, user, repository_id, "admin")
    if level != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Repository admin permission required"
        )

    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    target_membership = await _get_membership(db, workspace.organization_id, payload.user_id)
    if target_membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User is not an organization member"
        )

    existing = await db.scalar(
        select(RepositoryPermission).where(
            RepositoryPermission.repository_id == repository_id,
            RepositoryPermission.user_id == payload.user_id,
        )
    )
    if existing is None:
        db.add(
            RepositoryPermission(
                repository_id=repository_id, user_id=payload.user_id, permission=payload.permission
            )
        )
    else:
        existing.permission = payload.permission
    await db.commit()

    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=workspace.organization_id,
        action="repository.permission_granted",
        target_type="repository",
        target_id=str(repository_id),
        metadata={"user_id": str(payload.user_id), "permission": payload.permission},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"status": "granted"}
