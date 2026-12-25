"""HealthService behavior tests with deterministic fake checks."""

from __future__ import annotations

import asyncio
from typing import Any

from repomind_core.health import HealthService, make_redis_check


class FakePinger:
    """Records whether ping was called."""

    def __init__(self) -> None:
        self.calls = 0

    async def ping(self, **kwargs: Any) -> bool:
        self.calls += 1
        return True


async def _ok() -> None:
    return None


async def test_liveness_returns_service_identity() -> None:
    service = HealthService(service="api", version="1.2.3", checks={"database": _ok})

    result = service.liveness()

    assert result.status == "ok"
    assert result.service == "api"
    assert result.version == "1.2.3"


async def test_readiness_is_ready_when_all_checks_pass() -> None:
    pinger = FakePinger()
    service = HealthService(
        service="api",
        version="1.2.3",
        checks={"database": _ok, "redis": make_redis_check(pinger)},
        timeout_seconds=1.0,
    )

    result = await service.readiness()

    assert result.status == "ready"
    assert set(result.checks) == {"database", "redis"}
    assert all(check.status == "up" for check in result.checks.values())
    assert pinger.calls == 1


async def test_readiness_does_not_leak_exception_details() -> None:
    async def failing_check() -> None:
        raise RuntimeError("postgresql://user:canary-secret@db.internal/repomind")

    service = HealthService(
        service="api",
        version="1.2.3",
        checks={"database": failing_check},
        timeout_seconds=1.0,
    )

    result = await service.readiness()

    assert result.status == "not_ready"
    check = result.checks["database"]
    assert check.status == "down"
    assert check.detail == "check failed: RuntimeError"
    assert "canary-secret" not in (check.detail or "")


async def test_readiness_marks_slow_checks_as_timed_out() -> None:
    async def slow_check() -> None:
        await asyncio.sleep(0.2)

    service = HealthService(
        service="api",
        version="1.2.3",
        checks={"redis": slow_check},
        timeout_seconds=0.01,
    )

    result = await service.readiness()

    assert result.status == "not_ready"
    assert result.checks["redis"].status == "down"
    assert result.checks["redis"].detail == "timed out"
