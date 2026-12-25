"""Celery application and shared worker logging configuration."""

from __future__ import annotations

from celery import Celery
from celery.signals import setup_logging

from repomind_core.config import get_settings
from repomind_core.logging import configure_logging

settings = get_settings()

celery_app = Celery("repomind", broker=settings.redis_url)
celery_app.conf.update(
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
    enable_utc=True,
    result_expires=3600,
    result_serializer="json",
    task_acks_late=True,
    task_default_queue="default",
    task_ignore_result=True,
    task_reject_on_worker_lost=True,
    task_serializer="json",
    timezone="UTC",
    worker_hijack_root_logger=False,
    worker_prefetch_multiplier=1,
)


@setup_logging.connect
def configure_worker_logging(**_: object) -> None:
    """Use RepoMind's centralized structured logging instead of Celery's default."""

    configure_logging(
        level=settings.log_level,
        json_logs=settings.log_json,
        service="worker",
    )
