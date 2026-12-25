"""Celery background tasks for RepoMind."""

from __future__ import annotations

from typing import Any

from celery import shared_task

from repomind_core.logging import configure_logging, get_logger

configure_logging(level="INFO", json_logs=True, service="worker")
logger = get_logger("repomind.worker.tasks")


@shared_task(name="repomind.noop")  # type: ignore[untyped-decorator]
def noop(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """A no-op background job used to verify job integration."""
    logger.info("noop_task_executed", payload=payload or {})
    return {"status": "completed", "payload": payload or {}}


@shared_task(name="repomind.echo")  # type: ignore[untyped-decorator]
def echo(message: str) -> dict[str, Any]:
    logger.info("echo_task_executed", message=message)
    return {"status": "completed", "message": message}
