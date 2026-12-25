"""Test lab endpoints: safe static verification runs stored in the database."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.auth import CurrentUser
from repomind_api.authorization import (
    require_organization_membership,
    require_repository_permission,
)
from repomind_api.db import DbSession
from repomind_api.events import emit as emit_event
from repomind_api.ingestion import IngestionConfig
from repomind_api.models import (
    IngestionJob,
    Repository,
    TestResult,
    TestRun,
    Workspace,
)
from repomind_api.test_lab import check_python_syntax, discover_test_files

router = APIRouter(tags=["test-lab"])


class TestRunCounts(BaseModel):
    total: int = 0
    passed: int = 0
    failed: int = 0
    not_executed: int = 0


class TestRunResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID
    repository_name: str | None = None
    commit_sha: str | None
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    counts: TestRunCounts = TestRunCounts()


class TestResultResponse(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    duration_ms: int | None
    error_message: str | None


class TestRunDetailResponse(TestRunResponse):
    results: list[TestResultResponse]


def _run_response(run: TestRun, repo_name: str | None, counts: TestRunCounts) -> TestRunResponse:
    return TestRunResponse(
        id=run.id,
        organization_id=run.organization_id,
        repository_id=run.repository_id,
        repository_name=repo_name,
        commit_sha=run.commit_sha,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
        counts=counts,
    )


async def _counts_for_runs(
    db: AsyncSession, run_ids: list[uuid.UUID]
) -> dict[uuid.UUID, TestRunCounts]:
    counts: dict[uuid.UUID, TestRunCounts] = {run_id: TestRunCounts() for run_id in run_ids}
    if not run_ids:
        return counts
    rows = await db.execute(
        select(TestResult.test_run_id, TestResult.status).where(TestResult.test_run_id.in_(run_ids))
    )
    for run_id, result_status in rows.all():
        bucket = counts.setdefault(run_id, TestRunCounts())
        bucket.total += 1
        if result_status == "passed":
            bucket.passed += 1
        elif result_status == "failed":
            bucket.failed += 1
        else:
            bucket.not_executed += 1
    return counts


@router.post(
    "/repositories/{repository_id}/test-runs",
    response_model=TestRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run safe static verification on an ingested repository",
)
async def start_test_run(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> TestRunDetailResponse:
    repository, _ = await require_repository_permission(db, user, repository_id, "write")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    repo_path = IngestionConfig().storage_root / str(repository.id)
    if not repo_path.exists():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Repository is not available locally. Ingest it first.",
        )
    commit_sha = await db.scalar(
        select(IngestionJob.commit_sha)
        .where(IngestionJob.repository_id == repository.id, IngestionJob.commit_sha.is_not(None))
        .order_by(IngestionJob.created_at.desc())
        .limit(1)
    )
    run = TestRun(
        organization_id=workspace.organization_id,
        repository_id=repository.id,
        commit_sha=commit_sha,
        status="running",
        started_at=datetime.now(UTC),
    )
    db.add(run)
    await db.flush()
    await emit_event(
        repository.id,
        "test.started",
        f"Static verification started for {repository.name}",
        status="running",
        payload={"repository_id": str(repository.id)},
    )

    syntax_results, checked = await asyncio.to_thread(check_python_syntax, repo_path)
    test_files = await asyncio.to_thread(discover_test_files, repo_path)
    if checked >= 300:
        syntax_results.append(
            {
                "name": "syntax:<limit>",
                "status": "not_executed",
                "error_message": "Static check stopped after 300 Python files.",
            }
        )
    rows: list[TestResult] = []
    for item in syntax_results:
        rows.append(
            TestResult(
                test_run_id=run.id,
                name=str(item["name"]),
                status=str(item["status"]),
                error_message=item["error_message"],
            )
        )
    for test_file in test_files:
        rows.append(
            TestResult(
                test_run_id=run.id,
                name=test_file,
                status="not_executed",
                error_message=(
                    "Test execution is disabled in this environment. "
                    "Only static Python syntax checks were executed."
                ),
            )
        )
    db.add_all(rows)
    failed = any(row.status == "failed" for row in rows)
    run.status = "failed" if failed else "succeeded"
    run.finished_at = datetime.now(UTC)
    await db.commit()
    await emit_event(
        repository.id,
        "test.completed" if not failed else "test.failed",
        f"Static verification finished: {sum(1 for row in rows if row.status == 'passed')} passed",
        status="completed" if not failed else "failed",
        payload={
            "passed": sum(1 for row in rows if row.status == "passed"),
            "failed": sum(1 for row in rows if row.status == "failed"),
            "not_executed": sum(1 for row in rows if row.status == "not_executed"),
        },
    )

    counts = TestRunCounts(
        total=len(rows),
        passed=sum(1 for row in rows if row.status == "passed"),
        failed=sum(1 for row in rows if row.status == "failed"),
        not_executed=sum(1 for row in rows if row.status == "not_executed"),
    )
    return TestRunDetailResponse(
        **_run_response(run, repository.name, counts).model_dump(),
        results=[
            TestResultResponse(
                id=row.id,
                name=row.name,
                status=row.status,
                duration_ms=row.duration_ms,
                error_message=row.error_message,
            )
            for row in rows
        ],
    )


@router.get(
    "/organizations/{organization_id}/test-runs",
    response_model=list[TestRunResponse],
    summary="List test runs for an organization",
)
async def list_test_runs(
    organization_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repository_id: uuid.UUID | None = None,
    limit: int = 20,
) -> list[TestRunResponse]:
    await require_organization_membership(db, user, organization_id, "viewer")
    filters = [TestRun.organization_id == organization_id]
    if repository_id is not None:
        filters.append(TestRun.repository_id == repository_id)
    runs = list(
        await db.scalars(
            select(TestRun)
            .where(*filters)
            .order_by(TestRun.created_at.desc())
            .limit(max(1, min(limit, 100)))
        )
    )
    counts = await _counts_for_runs(db, [run.id for run in runs])
    repo_names: dict[uuid.UUID, str] = {}
    repo_ids = {run.repository_id for run in runs}
    if repo_ids:
        repo_rows = await db.execute(
            select(Repository.id, Repository.name).where(Repository.id.in_(repo_ids))
        )
        repo_names = {repo_id: name for repo_id, name in repo_rows.all()}
    return [
        _run_response(run, repo_names.get(run.repository_id), counts.get(run.id, TestRunCounts()))
        for run in runs
    ]


@router.get(
    "/test-runs/{test_run_id}",
    response_model=TestRunDetailResponse,
    summary="Get a test run and its results",
)
async def get_test_run(
    test_run_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> TestRunDetailResponse:
    run = await db.get(TestRun, test_run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found")
    await require_organization_membership(db, user, run.organization_id, "viewer")
    results = list(
        await db.scalars(
            select(TestResult)
            .where(TestResult.test_run_id == run.id)
            .order_by(TestResult.name.asc())
        )
    )
    counts = TestRunCounts(
        total=len(results),
        passed=sum(1 for row in results if row.status == "passed"),
        failed=sum(1 for row in results if row.status == "failed"),
        not_executed=sum(1 for row in results if row.status == "not_executed"),
    )
    repo_name = await db.scalar(select(Repository.name).where(Repository.id == run.repository_id))
    return TestRunDetailResponse(
        **_run_response(run, repo_name, counts).model_dump(),
        results=[
            TestResultResponse(
                id=row.id,
                name=row.name,
                status=row.status,
                duration_ms=row.duration_ms,
                error_message=row.error_message,
            )
            for row in results
        ],
    )
