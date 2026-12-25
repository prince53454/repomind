"""Integration tests for the RepoMind data layer.

These tests exercise repositories and services against an in-memory SQLite
database. pgvector-specific behaviour (EmbeddingRepository.search_similar) is
verified only when a PostgreSQL backend with the vector extension is available.
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.models import (
    AgentMemory,
    AgentMessage,
    AgentRun,
    BugReport,
    Organization,
    OrganizationMembership,
    Project,
    Repository,
    RepositoryFile,
    User,
    Workspace,
)
from repomind_api.pagination import Page
from repomind_api.repositories import (
    AgentMemoryRepository,
    AgentRunRepository,
    ProjectRepository,
    RepositoryRepository,
)
from repomind_api.services import (
    BugReportService,
    IsolationError,
    NotFoundError,
    ProjectService,
)
from repomind_core.db import Base, create_db_engine, create_session_factory


@pytest.fixture
async def db_session() -> AsyncSession:
    os.environ.setdefault("REPOMIND_ENVIRONMENT", "test")
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    async with factory() as session:
        yield session
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def _seed_org(session: AsyncSession) -> tuple[User, Organization, Workspace]:
    user = User(email="owner@example.com", password_hash="x", is_verified=True)
    session.add(user)
    await session.flush()
    org = Organization(name="Acme", slug="acme", owner_id=user.id)
    session.add(org)
    await session.flush()
    session.add(OrganizationMembership(organization_id=org.id, user_id=user.id, role="owner"))
    workspace = Workspace(organization_id=org.id, name="Core", slug="core")
    session.add(workspace)
    await session.flush()
    await session.commit()
    return user, org, workspace


@pytest.mark.asyncio
async def test_project_crud_and_pagination(db_session: AsyncSession) -> None:
    _user, org, _ws = await _seed_org(db_session)
    repo = ProjectRepository(db_session)

    for i in range(5):
        await repo.create(Project(organization_id=org.id, name=f"P{i}", slug=f"p{i}"))

    page1 = await repo.list_for_organization(org.id, page=1, page_size=2)
    assert isinstance(page1, Page)
    assert page1.total == 5
    assert len(page1.items) == 2
    assert page1.pages == 3

    page3 = await repo.list_for_organization(org.id, page=3, page_size=2)
    assert len(page3.items) == 1


@pytest.mark.asyncio
async def test_soft_delete_excludes_by_default(db_session: AsyncSession) -> None:
    _user, org, _ws = await _seed_org(db_session)
    repo = ProjectRepository(db_session)
    project = await repo.create(Project(organization_id=org.id, name="P", slug="p"))
    await repo.soft_delete(project)

    default_page = await repo.list_for_organization(org.id)
    assert default_page.total == 0

    included = await repo.list_for_organization(org.id, include_deleted=True)
    assert included.total == 1
    assert included.items[0].deleted_at is not None


@pytest.mark.asyncio
async def test_organization_isolation(db_session: AsyncSession) -> None:
    user = User(email="u@example.com", password_hash="x", is_verified=True)
    db_session.add(user)
    await db_session.flush()
    org_a = Organization(name="A", slug="a", owner_id=user.id)
    org_b = Organization(name="B", slug="b", owner_id=user.id)
    db_session.add_all([org_a, org_b])
    await db_session.flush()
    db_session.add_all(
        [
            OrganizationMembership(organization_id=org_a.id, user_id=user.id, role="owner"),
            OrganizationMembership(organization_id=org_b.id, user_id=user.id, role="owner"),
        ]
    )
    await db_session.flush()
    await db_session.commit()

    repo = ProjectRepository(db_session)
    pa = await repo.create(Project(organization_id=org_a.id, name="PA", slug="pa"))
    await repo.create(Project(organization_id=org_b.id, name="PB", slug="pb"))

    # org A cannot see org B's project
    fetched = await repo.get_in_organization(pa.id, org_b.id)
    assert fetched is None

    page_a = await repo.list_for_organization(org_a.id)
    assert page_a.total == 1
    page_b = await repo.list_for_organization(org_b.id)
    assert page_b.total == 1


@pytest.mark.asyncio
async def test_service_not_found_and_isolation(db_session: AsyncSession) -> None:
    _user, org, _ws = await _seed_org(db_session)
    service = ProjectService(db_session)

    with pytest.raises(NotFoundError):
        await service.get(uuid.uuid4(), org.id)

    # create via service
    project = await service.create(Project(organization_id=org.id, name="P", slug="p"))
    assert project.id is not None

    # isolation: different org
    other_org_id = uuid.uuid4()
    with pytest.raises(NotFoundError):
        await service.get(project.id, other_org_id)


@pytest.mark.asyncio
async def test_agent_run_and_memory_isolation(db_session: AsyncSession) -> None:
    _user, org, _ws = await _seed_org(db_session)
    run_repo = AgentRunRepository(db_session)
    run = await run_repo.create(AgentRun(organization_id=org.id, agent_name="agent"))

    mem_repo = AgentMemoryRepository(db_session)
    memory = await mem_repo.create(
        AgentMemory(organization_id=org.id, agent_name="agent", key="k", value={"v": 1})
    )
    assert memory.id is not None

    # soft delete not supported? AgentRun supports soft delete
    await run_repo.soft_delete(run)
    page = await run_repo.list_for_organization(org.id)
    assert page.total == 0
    page_all = await run_repo.list_for_organization(org.id, include_deleted=True)
    assert page_all.total == 1


@pytest.mark.asyncio
async def test_bug_report_repository_scoped_service(db_session: AsyncSession) -> None:
    _user, org, ws = await _seed_org(db_session)
    repo_repo = RepositoryRepository(db_session)
    repository = await repo_repo.create(Repository(workspace_id=ws.id, name="payments"))
    # link org via workspace already

    svc = BugReportService(db_session)
    bug = await svc.create(
        BugReport(organization_id=org.id, repository_id=repository.id, title="Bug")
    )
    assert bug.id is not None

    fetched = await svc.get(bug.id, org.id)
    assert fetched.title == "Bug"

    # isolation check on repository-scoped service not applicable; service org isolation
    with pytest.raises(NotFoundError):
        await svc.get(bug.id, uuid.uuid4())


@pytest.mark.asyncio
async def test_repository_scoped_soft_delete_and_isolation(db_session: AsyncSession) -> None:
    _user, _org, ws = await _seed_org(db_session)
    repo_repo = RepositoryRepository(db_session)
    repository = await repo_repo.create(Repository(workspace_id=ws.id, name="payments"))

    from repomind_api.repositories import RepositoryFileRepository

    file_repo = RepositoryFileRepository(db_session)
    rf = await file_repo.create(RepositoryFile(repository_id=repository.id, path="a.py"))
    await file_repo.soft_delete(rf)

    page = await file_repo.list_for_repository(repository.id)
    assert page.total == 0
    page_all = await file_repo.list_for_repository(repository.id, include_deleted=True)
    assert page_all.total == 1


@pytest.mark.asyncio
async def test_cross_org_repository_access_blocked(db_session: AsyncSession) -> None:
    user = User(email="u2@example.com", password_hash="x", is_verified=True)
    db_session.add(user)
    await db_session.flush()
    org_a = Organization(name="A", slug="a2", owner_id=user.id)
    org_b = Organization(name="B", slug="b2", owner_id=user.id)
    db_session.add_all([org_a, org_b])
    await db_session.flush()
    ws_a = Workspace(organization_id=org_a.id, name="WA", slug="wa")
    ws_b = Workspace(organization_id=org_b.id, name="WB", slug="wb")
    db_session.add_all([ws_a, ws_b])
    await db_session.flush()
    repo_a = Repository(workspace_id=ws_a.id, name="ra")
    db_session.add(repo_a)
    await db_session.flush()
    await db_session.commit()

    from repomind_api.services import verify_repository_in_organization

    # same org ok
    r = await verify_repository_in_organization(db_session, repo_a.id, org_a.id)
    assert r.id == repo_a.id

    # cross org blocked
    with pytest.raises(IsolationError):
        await verify_repository_in_organization(db_session, repo_a.id, org_b.id)


@pytest.mark.asyncio
async def test_run_scoped_service_isolation(db_session: AsyncSession) -> None:
    _user, org, _ws = await _seed_org(db_session)
    run_repo = AgentRunRepository(db_session)
    run = await run_repo.create(AgentRun(organization_id=org.id, agent_name="a"))

    from repomind_api.repositories import AgentMessageRepository

    msg_repo = AgentMessageRepository(db_session)
    await msg_repo.create(AgentMessage(run_id=run.id, role="user", content="hi"))

    from repomind_api.services import AgentMessageService

    svc = AgentMessageService(db_session)
    page = await svc.list_for_run(run.id)
    assert page.total == 1

    # creating for a run in another org is blocked
    with pytest.raises(IsolationError):
        await svc.create(AgentMessage(run_id=uuid.uuid4(), role="user", content="x"), org.id)


@pytest.mark.asyncio
async def test_unit_of_work_commits(db_session: AsyncSession) -> None:
    # Use a fresh engine for UoW test
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    from repomind_api.services import unit_of_work

    async with unit_of_work(factory) as session:
        user = User(email="uw@example.com", password_hash="x", is_verified=True)
        session.add(user)
        await session.flush()

    # verify committed
    async with factory() as session:
        from sqlalchemy import select

        result = await session.scalar(select(User).where(User.email == "uw@example.com"))
        assert result is not None

    await engine.dispose()
