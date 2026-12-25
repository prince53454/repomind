"""Celery application configuration tests that do not need a broker."""

from __future__ import annotations

from repomind_workers.celery_app import celery_app, settings


def test_celery_uses_json_and_reliable_delivery_defaults() -> None:
    conf = celery_app.conf

    assert celery_app.main == "repomind"
    assert conf.broker_url == settings.redis_url
    assert conf.task_serializer == "json"
    assert conf.result_serializer == "json"
    assert conf.accept_content == ["json"]
    assert conf.enable_utc is True
    assert conf.timezone == "UTC"
    assert conf.task_acks_late is True
    assert conf.task_reject_on_worker_lost is True
    assert conf.worker_prefetch_multiplier == 1
    assert conf.task_default_queue == "default"


def test_celery_does_not_configure_a_result_backend() -> None:
    # PostgreSQL owns durable state; Redis is only a broker for this foundation.
    assert celery_app.conf.result_backend is None
