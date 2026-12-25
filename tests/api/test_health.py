"""HTTP contract tests for the health endpoints."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from repomind_api.health import get_health_service
from repomind_api.main import create_app
from repomind_core.config import Settings
from repomind_core.health import (
    ComponentHealth,
    LivenessResponse,
    ReadinessResponse,
)


class FakeHealthService:
    """Deterministic replacement for dependency checks in API tests."""

    def __init__(self, result: ReadinessResponse) -> None:
        self._result = result

    def liveness(self) -> LivenessResponse:
        return LivenessResponse(service="api", version="test-version")

    async def readiness(self) -> ReadinessResponse:
        return self._result

    def set_readiness(self, result: ReadinessResponse) -> None:
        self._result = result


def _test_settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        log_level="WARNING",
        log_json=True,
        database_url="postgresql+asyncpg://repomind:test@localhost:5432/repomind_test",
        redis_url="redis://localhost:6379/15",
        health_check_timeout_seconds=0.5,
    )


def _readiness_result(status: str) -> ReadinessResponse:
    if status == "ready":
        checks = {
            "database": ComponentHealth(status="up", latency_ms=1.2),
            "redis": ComponentHealth(status="up", latency_ms=0.4),
        }
        return ReadinessResponse(
            status="ready", service="api", version="test-version", checks=checks
        )
    checks = {
        "database": ComponentHealth(status="down", latency_ms=0.5, detail="check failed"),
        "redis": ComponentHealth(status="up", latency_ms=0.4),
    }
    return ReadinessResponse(
        status="not_ready", service="api", version="test-version", checks=checks
    )


@pytest.fixture
def api_client() -> Iterator[tuple[TestClient, FakeHealthService]]:
    app = create_app(_test_settings())
    fake = FakeHealthService(_readiness_result("ready"))
    app.dependency_overrides[get_health_service] = lambda: fake
    with TestClient(app) as client:
        yield client, fake


def test_liveness_does_not_require_dependencies(
    api_client: tuple[TestClient, FakeHealthService],
) -> None:
    client, _ = api_client

    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api", "version": "test-version"}
    assert response.headers.get("x-request-id")


def test_readiness_returns_200_when_dependencies_are_up(
    api_client: tuple[TestClient, FakeHealthService],
) -> None:
    client, _ = api_client

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"]["status"] == "up"
    assert body["checks"]["redis"]["status"] == "up"


def test_readiness_returns_503_when_a_dependency_is_down(
    api_client: tuple[TestClient, FakeHealthService],
) -> None:
    client, fake = api_client
    fake.set_readiness(_readiness_result("not_ready"))

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"]["status"] == "down"
    assert body["checks"]["redis"]["status"] == "up"


def test_request_id_is_echoed_only_when_safe(
    api_client: tuple[TestClient, FakeHealthService],
) -> None:
    client, _ = api_client

    safe_response = client.get(
        "/api/v1/health/live",
        headers={"X-Request-ID": "req-abc.123"},
    )
    unsafe_response = client.get(
        "/api/v1/health/live",
        headers={"X-Request-ID": "bad request id"},
    )

    assert safe_response.headers["x-request-id"] == "req-abc.123"
    generated = unsafe_response.headers["x-request-id"]
    assert generated != "bad request id"
    assert len(generated) == 32


def test_cors_allows_the_local_web_origin(
    api_client: tuple[TestClient, FakeHealthService],
) -> None:
    client, _ = api_client

    response = client.get(
        "/api/v1/health/live",
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
