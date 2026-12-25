"""Service layer for RepoMind PostgreSQL data entities.

Services wrap the repository layer with transaction boundaries, organization-level
isolation checks and cross-entity invariants. Repositories perform the actual
queries; services never issue queries directly. Service methods flush changes
but do not commit, leaving the transaction boundary to the caller (an endpoint
or a :class:`UnitOfWork`).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, TypeVar

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from repomind_api.models import (
    AgentMemory,
    AgentRun,
    BugReport,
    CodePatch,
    Investigation,
    ModelConfiguration,
    Notification,
    Project,
    Repository,
    SecurityFinding,
    TestRun,
    UsageRecord,
    Workspace,
)
from repomind_api.pagination import Page
from repomind_api.repositories import (
    AgentMemoryRepository,
    AgentMessageRepository,
    AgentRunRepository,
    AgentTaskRepository,
    BugReportRepository,
    CodePatchRepository,
    InvestigationRepository,
    ModelConfigurationRepository,
    NotificationRepository,
    ProjectRepository,
    RepositoryRepository,
    SecurityFindingRepository,
    TestRunRepository,
    UsageRecordRepository,
)

ModelT = TypeVar("ModelT")


class ServiceError(Exception):
    """Base class for service-layer errors."""


class NotFoundError(ServiceError):
    """Raised when an entity cannot be found within the requested scope."""


class ConflictError(ServiceError):
    """Raised when an operation conflicts with existing data."""


class PermissionDeniedError(ServiceError):
    """Raised when an actor lacks permission for an operation."""


class IsolationError(ServiceError):
    """Raised when cross-organization or cross-scope access is attempted."""


@dataclass
class UnitOfWork:
    """Async transaction boundary wrapping an async session factory.

    Services flush changes; the unit of work commits on successful exit and
    rolls back on exception.
    """

    session_factory: async_sessionmaker[AsyncSession]
    _session: AsyncSession | None = field(default=None, init=False, repr=False)

    async def __aenter__(self) -> AsyncSession:
        self._session = self.session_factory()
        return self._session

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        assert self._session is not None
        if exc_type is not None:
            await self._session.rollback()
        else:
            await self._session.commit()
        await self._session.close()
        self._session = None


class BaseService[ModelT]:
    """Common helpers for scoped service classes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session


class OrganizationScopedService(BaseService[ModelT]):
    """CRUD service for entities that belong to an organization."""

    repository_cls: type[Any]

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
        self.repository = self.repository_cls(session)

    async def get(self, entity_id: uuid.UUID, organization_id: uuid.UUID) -> ModelT:
        instance = await self.repository.get_in_organization(entity_id, organization_id)
        if instance is None:
            raise NotFoundError("Entity not found in organization")
        return instance  # type: ignore[no-any-return]

    async def list(
        self,
        organization_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 50,
        include_deleted: bool = False,
    ) -> Page[ModelT]:
        return await self.repository.list_for_organization(  # type: ignore[no-any-return]
            organization_id, page=page, page_size=page_size, include_deleted=include_deleted
        )

    async def create(self, instance: ModelT) -> ModelT:
        return await self.repository.create(instance)  # type: ignore[no-any-return]

    async def update(self, instance: ModelT) -> ModelT:
        return await self.repository.save(instance)  # type: ignore[no-any-return]

    async def soft_delete(self, instance: ModelT) -> ModelT:
        if not hasattr(instance, "deleted_at"):
            raise ServiceError("Entity does not support soft deletion")
        return await self.repository.soft_delete(instance)  # type: ignore[no-any-return]

    async def hard_delete(self, instance: ModelT) -> None:
        await self.repository.delete(instance)


class RepositoryScopedService(BaseService[ModelT]):
    """CRUD service for entities that belong to a repository."""

    repository_cls: type[Any]

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
        self.repository = self.repository_cls(session)
        self._repository_repo = RepositoryRepository(session)

    async def _verify_repository_in_organization(
        self, repository_id: uuid.UUID, organization_id: uuid.UUID
    ) -> Repository:
        repository = await self._repository_repo.get(repository_id)
        if repository is None:
            raise NotFoundError("Repository not found")
        workspace = await self.session.get(Workspace, repository.workspace_id)
        if workspace is None or workspace.organization_id != organization_id:
            raise IsolationError("Repository does not belong to organization")
        if getattr(repository, "deleted_at", None) is not None:
            raise NotFoundError("Repository is deleted")
        return repository

    async def get(self, entity_id: uuid.UUID) -> ModelT:
        instance = await self.repository.get(entity_id)
        if instance is None:
            raise NotFoundError("Entity not found")
        return instance  # type: ignore[no-any-return]

    async def list_for_repository(
        self,
        repository_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 50,
        include_deleted: bool = False,
    ) -> Page[ModelT]:
        return await self.repository.list_for_repository(  # type: ignore[no-any-return]
            repository_id, page=page, page_size=page_size, include_deleted=include_deleted
        )

    async def create(self, instance: ModelT, organization_id: uuid.UUID) -> ModelT:
        repository_id = getattr(instance, "repository_id", None)
        if repository_id is not None:
            await self._verify_repository_in_organization(repository_id, organization_id)
        return await self.repository.create(instance)  # type: ignore[no-any-return]

    async def update(self, instance: ModelT) -> ModelT:
        return await self.repository.save(instance)  # type: ignore[no-any-return]

    async def soft_delete(self, instance: ModelT) -> ModelT:
        if not hasattr(instance, "deleted_at"):
            raise ServiceError("Entity does not support soft deletion")
        return await self.repository.soft_delete(instance)  # type: ignore[no-any-return]

    async def hard_delete(self, instance: ModelT) -> None:
        await self.repository.delete(instance)


class RunScopedService(BaseService[ModelT]):
    """CRUD service for entities that belong to an agent run."""

    repository_cls: type[Any]

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
        self.repository = self.repository_cls(session)
        self._run_repo = AgentRunRepository(session)

    async def _verify_run_in_organization(
        self, run_id: uuid.UUID, organization_id: uuid.UUID
    ) -> AgentRun:
        run = await self._run_repo.get_in_organization(run_id, organization_id)
        if run is None:
            raise IsolationError("Agent run not found in organization")
        return run

    async def list_for_run(
        self, run_id: uuid.UUID, *, page: int = 1, page_size: int = 50
    ) -> Page[ModelT]:
        return await self.repository.list_for_run(run_id, page=page, page_size=page_size)  # type: ignore[no-any-return]

    async def create(self, instance: ModelT, organization_id: uuid.UUID) -> ModelT:
        run_id = getattr(instance, "run_id", None)
        if run_id is not None:
            await self._verify_run_in_organization(run_id, organization_id)
        return await self.repository.create(instance)  # type: ignore[no-any-return]

    async def update(self, instance: ModelT) -> ModelT:
        return await self.repository.save(instance)  # type: ignore[no-any-return]

    async def hard_delete(self, instance: ModelT) -> None:
        await self.repository.delete(instance)


# Concrete organization-scoped services.


class ProjectService(OrganizationScopedService[Project]):
    repository_cls = ProjectRepository


class InvestigationService(OrganizationScopedService[Investigation]):
    repository_cls = InvestigationRepository


class BugReportService(OrganizationScopedService[BugReport]):
    repository_cls = BugReportRepository


class SecurityFindingService(OrganizationScopedService[SecurityFinding]):
    repository_cls = SecurityFindingRepository


class AgentRunService(OrganizationScopedService[AgentRun]):
    repository_cls = AgentRunRepository


class AgentMemoryService(OrganizationScopedService[AgentMemory]):
    repository_cls = AgentMemoryRepository


class TestRunService(OrganizationScopedService[TestRun]):
    repository_cls = TestRunRepository


class UsageRecordService(OrganizationScopedService[UsageRecord]):
    repository_cls = UsageRecordRepository


class NotificationService(OrganizationScopedService[Notification]):
    repository_cls = NotificationRepository


class ModelConfigurationService(OrganizationScopedService[ModelConfiguration]):
    repository_cls = ModelConfigurationRepository


# Concrete repository-scoped services.


class CodePatchService(RepositoryScopedService[CodePatch]):
    repository_cls = CodePatchRepository


# Concrete run-scoped services.


class AgentMessageService(RunScopedService[Any]):
    repository_cls = AgentMessageRepository


class AgentTaskService(RunScopedService[Any]):
    repository_cls = AgentTaskRepository


async def verify_repository_in_organization(
    session: AsyncSession, repository_id: uuid.UUID, organization_id: uuid.UUID
) -> Repository:
    """Verify a repository belongs to an organization, raising on mismatch."""
    repository_repo = RepositoryRepository(session)
    repository = await repository_repo.get(repository_id)
    if repository is None:
        raise NotFoundError("Repository not found")
    workspace = await session.get(Workspace, repository.workspace_id)
    if workspace is None or workspace.organization_id != organization_id:
        raise IsolationError("Repository does not belong to organization")
    if getattr(repository, "deleted_at", None) is not None:
        raise NotFoundError("Repository is deleted")
    return repository


@asynccontextmanager
async def unit_of_work(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Convenience async context manager for transactional service calls."""
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
