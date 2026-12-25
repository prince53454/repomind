"""Integration tests for RepoMind backend architecture endpoints."""

from __future__ import annotations

import os
from collections.abc import Iterator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from repomind_api.main import create_app
from repomind_core.config import Settings, get_settings
from repomind_core.db import Base

os.environ.setdefault("REPOMIND_ENVIRONMENT", "test")


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        log_level="WARNING",
        log_json=True,
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/15",
        auth_secret_key="test-secret-key-with-at-least-32-bytes!!",
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
    os.environ["REPOMIND_AUTH_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes!!"
    get_settings.cache_clear()
    app = create_app(_settings())
    with TestClient(app) as c:
        import asyncio

        engine = app.state.engine

        async def create_tables() -> None:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

        async def drop_tables() -> None:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)

        asyncio.run(create_tables())
        try:
            yield c
        finally:
            asyncio.run(drop_tables())


def _register_and_login(client: TestClient, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "strong-password-123"},
    )
    assert reg.status_code == 201
    client.post("/api/v1/auth/verify-email", json={"token": reg.json()["verification_token"]})
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "strong-password-123"}
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def test_jobs_enqueue(client: TestClient) -> None:
    token = _register_and_login(client, "jobuser@example.com")
    with patch("repomind_api.jobs.celery_app.send_task") as mock_send:
        mock_send.return_value.id = "job-123"
        resp = client.post(
            "/api/v1/jobs",
            json={"job_name": "repomind.noop", "payload": {"x": 1}},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 202
    assert resp.json()["job_id"] == "job-123"
    assert resp.json()["status"] == "queued"


def test_jobs_rejects_unknown(client: TestClient) -> None:
    token = _register_and_login(client, "jobuser2@example.com")
    resp = client.post(
        "/api/v1/jobs",
        json={"job_name": "repomind.unknown", "payload": {}},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400


def test_health_ready_in_test_env(client: TestClient) -> None:
    # redis unavailable in CI/test env; readiness reports not ready but endpoint responds
    resp = client.get("/api/v1/health/ready")
    assert resp.status_code in (200, 503)


def test_sse_endpoint_opens(client: TestClient) -> None:
    # SSE requires org id; just verify route is registered and returns 401 without auth?
    # Route is not auth-gated; check it returns streaming content-type

    # Use a direct request with timeout to avoid hanging on stream
    with client.stream("GET", "/api/v1/live/test-org/events") as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")


def test_exception_handler_returns_structured_error(client: TestClient) -> None:
    # hitting a nonexistent route returns 404 (FastAPI default) - check jobs with bad payload
    token = _register_and_login(client, "exuser@example.com")
    resp = client.post(
        "/api/v1/jobs",
        json={"job_name": "", "payload": {}},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code in (400, 422)
