"""Repository layer for RepoMind PostgreSQL entities."""

from __future__ import annotations

from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.models import (
    AgentMemory,
    AgentMessage,
    AgentRun,
    AgentTask,
    BugReport,
    CodeChunk,
    CodeDependency,
    CodePatch,
    CodeSymbol,
    Embedding,
    Investigation,
    ModelConfiguration,
    Notification,
    Project,
    Repository,
    RepositoryBranch,
    RepositoryCommit,
    RepositoryFile,
    SecurityFinding,
    TestResult,
    TestRun,
    UsageRecord,
)
from repomind_api.pagination import Page

ModelT = TypeVar("ModelT")


class BaseRepository[ModelT]:
    """Common CRUD and pagination helpers."""

    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    async def get(self, entity_id: UUID) -> ModelT | None:
        return await self.session.get(self.model, entity_id)

    async def create(self, instance: ModelT) -> ModelT:
        self.session.add(instance)
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def save(self, instance: ModelT) -> ModelT:
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def delete(self, instance: ModelT) -> None:
        await self.session.delete(instance)
        await self.session.flush()


class OrganizationScopedRepository(BaseRepository[ModelT]):
    """Repository helpers for entities that belong to an organization."""

    organization_field = "organization_id"
    soft_delete_field = "deleted_at"

    async def get_in_organization(self, entity_id: UUID, organization_id: UUID) -> ModelT | None:
        statement = select(self.model).where(
            self.model.id == entity_id,  # type: ignore[attr-defined]
            getattr(self.model, self.organization_field) == organization_id,
        )
        if hasattr(self.model, self.soft_delete_field):
            statement = statement.where(getattr(self.model, self.soft_delete_field).is_(None))
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def list_for_organization(
        self,
        organization_id: UUID,
        *,
        page: int = 1,
        page_size: int = 50,
        include_deleted: bool = False,
    ) -> Page[ModelT]:
        filters = [getattr(self.model, self.organization_field) == organization_id]
        if hasattr(self.model, self.soft_delete_field) and not include_deleted:
            filters.append(getattr(self.model, self.soft_delete_field).is_(None))

        total_statement = select(func.count()).select_from(self.model).where(*filters)
        total = int((await self.session.execute(total_statement)).scalar_one())

        statement = (
            select(self.model)
            .where(*filters)
            .order_by(getattr(self.model, "created_at").desc())  # noqa: B009
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.session.execute(statement)
        return Page(items=list(result.scalars().all()), total=total, page=page, page_size=page_size)

    async def soft_delete(self, instance: ModelT) -> ModelT:
        setattr(instance, self.soft_delete_field, _utcnow())
        await self.session.flush()
        await self.session.refresh(instance)
        return instance


class RepositoryScopedRepository(BaseRepository[ModelT]):
    """Repository helpers for entities that belong to a repository."""

    soft_delete_field = "deleted_at"

    async def soft_delete(self, instance: ModelT) -> ModelT:
        if not hasattr(instance, self.soft_delete_field):
            raise AttributeError(self.soft_delete_field)
        setattr(instance, self.soft_delete_field, _utcnow())
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def list_for_repository(
        self,
        repository_id: UUID,
        *,
        page: int = 1,
        page_size: int = 50,
        include_deleted: bool = False,
    ) -> Page[ModelT]:
        filters = [getattr(self.model, "repository_id") == repository_id]  # noqa: B009
        if hasattr(self.model, self.soft_delete_field) and not include_deleted:
            filters.append(getattr(self.model, self.soft_delete_field).is_(None))

        total_statement = select(func.count()).select_from(self.model).where(*filters)
        total = int((await self.session.execute(total_statement)).scalar_one())

        statement = (
            select(self.model)
            .where(*filters)
            .order_by(getattr(self.model, "created_at").desc())  # noqa: B009
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.session.execute(statement)
        return Page(items=list(result.scalars().all()), total=total, page=page, page_size=page_size)


class RunScopedRepository(BaseRepository[ModelT]):
    """Repository helpers for entities that belong to an agent run."""

    async def list_for_run(
        self, run_id: UUID, *, page: int = 1, page_size: int = 50
    ) -> Page[ModelT]:
        filters = [getattr(self.model, "run_id") == run_id]  # noqa: B009
        total_statement = select(func.count()).select_from(self.model).where(*filters)
        total = int((await self.session.execute(total_statement)).scalar_one())
        statement = (
            select(self.model)
            .where(*filters)
            .order_by(getattr(self.model, "created_at").asc())  # noqa: B009
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.session.execute(statement)
        return Page(items=list(result.scalars().all()), total=total, page=page, page_size=page_size)


def _utcnow() -> Any:
    from datetime import UTC, datetime

    return datetime.now(UTC)


# Convenience repository classes.
class ProjectRepository(OrganizationScopedRepository[Project]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Project)


class InvestigationRepository(OrganizationScopedRepository[Investigation]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Investigation)


class BugReportRepository(OrganizationScopedRepository[BugReport]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, BugReport)


class SecurityFindingRepository(OrganizationScopedRepository[SecurityFinding]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SecurityFinding)


class AgentRunRepository(OrganizationScopedRepository[AgentRun]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AgentRun)


class AgentMemoryRepository(OrganizationScopedRepository[AgentMemory]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AgentMemory)


class TestRunRepository(OrganizationScopedRepository[TestRun]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, TestRun)


class UsageRecordRepository(OrganizationScopedRepository[UsageRecord]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, UsageRecord)


class NotificationRepository(OrganizationScopedRepository[Notification]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Notification)


class ModelConfigurationRepository(OrganizationScopedRepository[ModelConfiguration]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ModelConfiguration)


class RepositoryRepository(BaseRepository[Repository]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Repository)


class RepositoryBranchRepository(RepositoryScopedRepository[RepositoryBranch]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, RepositoryBranch)


class RepositoryCommitRepository(RepositoryScopedRepository[RepositoryCommit]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, RepositoryCommit)


class RepositoryFileRepository(RepositoryScopedRepository[RepositoryFile]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, RepositoryFile)


class CodeSymbolRepository(RepositoryScopedRepository[CodeSymbol]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CodeSymbol)


class CodeDependencyRepository(RepositoryScopedRepository[CodeDependency]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CodeDependency)


class CodeChunkRepository(RepositoryScopedRepository[CodeChunk]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CodeChunk)


class CodePatchRepository(RepositoryScopedRepository[CodePatch]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CodePatch)


class AgentMessageRepository(RunScopedRepository[AgentMessage]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AgentMessage)


class AgentTaskRepository(RunScopedRepository[AgentTask]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AgentTask)


class TestResultRepository(BaseRepository[TestResult]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, TestResult)

    async def list_for_test_run(
        self, test_run_id: UUID, *, page: int = 1, page_size: int = 50
    ) -> Page[TestResult]:
        filters = [TestResult.test_run_id == test_run_id]
        total_statement = select(func.count()).select_from(TestResult).where(*filters)
        total = int((await self.session.execute(total_statement)).scalar_one())
        statement = (
            select(TestResult)
            .where(*filters)
            .order_by(TestResult.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.session.execute(statement)
        return Page(items=list(result.scalars().all()), total=total, page=page, page_size=page_size)


class EmbeddingRepository(BaseRepository[Embedding]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Embedding)

    async def search_similar(
        self, query_vector: list[float], *, limit: int = 10
    ) -> list[Embedding]:
        statement = (
            select(Embedding)
            .order_by(Embedding.embedding.cosine_distance(query_vector))
            .limit(limit)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
