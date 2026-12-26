"""Database-backed ingestion job runner.

The runner polls queued ingestion jobs, claims one at a time with row locking
(``SKIP LOCKED`` where the database supports it), and runs the ingestion engine
in its own database session. Multiple API processes can run the loop safely
because a job is claimed inside a transaction before it starts.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from repomind_api.events import emit as emit_event
from repomind_api.ingestion import IngestionEngine, IngestionError, _redact_secrets
from repomind_api.models import IngestionJob
from repomind_core.config import Settings
from repomind_core.logging import get_logger

logger = get_logger("repomind.api.job_runner")

STALE_JOB_AFTER = timedelta(minutes=120)
INGESTION_JOB_TIMEOUT_SECONDS = 5400
STALE_RECOVERY_INTERVAL = timedelta(minutes=2)


async def requeue_orphaned_jobs(session_factory: async_sessionmaker[AsyncSession]) -> int:
    """Return jobs left in ``running`` by a previous process to the queue.

    Called once when the API starts, before the worker claims new jobs. A job
    that is still ``running`` at startup belonged to the process that exited,
    so it must not block the queue.
    """

    async with session_factory() as session:
        result = await session.execute(
            update(IngestionJob)
            .where(IngestionJob.status == "running")
            .values(status="queued", error_message=None, finished_at=None)
        )
        await session.commit()
        return int(result.rowcount or 0)  # type: ignore[attr-defined]


async def recover_stale_jobs(session_factory: async_sessionmaker[AsyncSession]) -> int:
    """Return jobs left in ``running`` by a crashed process to the queue."""

    cutoff = datetime.now(UTC) - STALE_JOB_AFTER
    async with session_factory() as session:
        result = await session.execute(
            update(IngestionJob)
            .where(IngestionJob.status == "running", IngestionJob.started_at < cutoff)
            .values(status="queued")
        )
        await session.commit()
        return int(result.rowcount or 0)  # type: ignore[attr-defined]


async def _claim_next_job(session_factory: async_sessionmaker[AsyncSession]) -> uuid.UUID | None:
    async with session_factory() as session:
        statement = (
            select(IngestionJob)
            .where(IngestionJob.status == "queued")
            .order_by(IngestionJob.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = await session.scalar(statement)
        if job is None:
            return None
        job.status = "running"
        job.started_at = datetime.now(UTC)
        job.attempt += 1
        job.error_message = None
        await session.commit()
        return job.id


async def process_job(session_factory: async_sessionmaker[AsyncSession], job_id: uuid.UUID) -> bool:
    """Run a claimed job. Return True when the job succeeded."""

    async with session_factory() as session:
        engine = IngestionEngine(session)
        job = await session.get(IngestionJob, job_id)
        if job is None:
            return False
        clone_url = job.clone_url
        mission_id = job.id
        try:
            if not clone_url:
                raise IngestionError("Clone URL is missing for this ingestion job")
            await emit_event(
                mission_id,
                "repository.scan_started",
                f"Scanning repository {job.repository_id}",
                status="running",
                payload={"repository_id": str(job.repository_id), "branch": job.branch},
            )
            try:
                await asyncio.wait_for(
                    engine.run_job(job_id, clone_url=clone_url),
                    timeout=INGESTION_JOB_TIMEOUT_SECONDS,
                )
            except TimeoutError as exc:
                raise IngestionError(
                    f"Ingestion job timed out after {INGESTION_JOB_TIMEOUT_SECONDS} seconds"
                ) from exc
            await session.commit()
            await emit_event(
                mission_id,
                "repository.scan_completed",
                f"Indexed {job.file_count} files",
                status="completed",
                payload={"repository_id": str(job.repository_id), "file_count": job.file_count},
            )
            logger.info(
                "ingestion_job_succeeded",
                job_id=str(job_id),
                repository_id=str(job.repository_id),
                files=job.file_count,
            )
            return True
        except asyncio.CancelledError:
            await session.rollback()
            await asyncio.shield(_reset_job(session_factory, job_id, "queued", None))
            raise
        except Exception as exc:
            await session.rollback()
            # The engine rolls back with the session, so write the failure state here.
            await _reset_job(session_factory, job_id, "failed", _redact_secrets(str(exc))[:2000])
            await emit_event(
                mission_id,
                "mission.failed",
                "Ingestion failed",
                status="failed",
                payload={"error": _redact_secrets(str(exc))[:500]},
            )
            logger.warning(
                "ingestion_job_failed",
                job_id=str(job_id),
                error_type=type(exc).__name__,
            )
            return False


async def _reset_job(
    session_factory: async_sessionmaker[AsyncSession],
    job_id: uuid.UUID,
    status: str,
    error_message: str | None,
) -> None:
    async with session_factory() as cleanup:
        job = await cleanup.get(IngestionJob, job_id)
        if job is None or job.status != "running":
            return
        job.status = status
        job.error_message = error_message
        if status == "failed":
            job.finished_at = datetime.now(UTC)
        await cleanup.commit()


async def process_next_job(session_factory: async_sessionmaker[AsyncSession]) -> bool:
    """Claim and run at most one queued job. Return True if a job was processed."""

    job_id = await _claim_next_job(session_factory)
    if job_id is None:
        return False
    await process_job(session_factory, job_id)
    return True


async def ingestion_worker_loop(
    session_factory: async_sessionmaker[AsyncSession], settings: Settings
) -> None:
    """Continuously process queued ingestion jobs until cancelled."""

    try:
        orphaned = await requeue_orphaned_jobs(session_factory)
        if orphaned:
            logger.info("ingestion_orphaned_jobs_requeued", count=orphaned)
    except Exception:
        await asyncio.sleep(settings.ingestion_worker_poll_seconds)
    try:
        recovered = await recover_stale_jobs(session_factory)
        if recovered:
            logger.info("ingestion_stale_jobs_recovered", count=recovered)
    except Exception:
        await asyncio.sleep(settings.ingestion_worker_poll_seconds)
    last_recovery = datetime.now(UTC)
    while True:
        processed = False
        try:
            processed = await process_next_job(session_factory)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("ingestion_worker_iteration_failed")
        now = datetime.now(UTC)
        if now - last_recovery >= STALE_RECOVERY_INTERVAL:
            last_recovery = now
            try:
                recovered = await recover_stale_jobs(session_factory)
                if recovered:
                    logger.info("ingestion_stale_jobs_recovered", count=recovered)
            except Exception:
                logger.exception("ingestion_stale_recovery_failed")
        await asyncio.sleep(settings.ingestion_worker_poll_seconds if not processed else 0.05)


def start_ingestion_worker(
    session_factory: async_sessionmaker[AsyncSession], settings: Settings
) -> asyncio.Task[None] | None:
    """Start the background ingestion worker loop when enabled."""

    if not settings.ingestion_worker_enabled or settings.environment == "test":
        return None
    return asyncio.create_task(ingestion_worker_loop(session_factory, settings))


async def stop_ingestion_worker(task: asyncio.Task[None] | None) -> None:
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError, Exception):
        await task
