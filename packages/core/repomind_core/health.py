"""Health models, dependency checks and the reusable HealthService."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from time import perf_counter
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncEngine

from repomind_core.db import ping_database
from repomind_core.logging import get_logger

logger = get_logger("repomind.health")

Check = Callable[[], Awaitable[None]]


class AsyncPinger(Protocol):
    """Minimal async Redis-like client interface needed by the readiness check."""

    def ping(self, **kwargs: Any) -> Awaitable[bool]: ...


class ComponentHealth(BaseModel):
    """Health of one backing dependency."""

    status: Literal["up", "down"]
    latency_ms: float | None = Field(default=None, ge=0)
    detail: str | None = None


class LivenessResponse(BaseModel):
    """Response for a process liveness probe."""

    status: Literal["ok"] = "ok"
    service: str
    version: str


class ReadinessResponse(BaseModel):
    """Response for a dependency readiness probe."""

    status: Literal["ready", "not_ready"]
    service: str
    version: str
    checks: dict[str, ComponentHealth]


def make_database_check(engine: AsyncEngine) -> Check:
    """Build a readiness check for PostgreSQL."""

    async def check() -> None:
        await ping_database(engine)

    return check


def make_redis_check(client: AsyncPinger) -> Check:
    """Build a readiness check for Redis."""

    async def check() -> None:
        await client.ping()

    return check


class HealthService:
    """Runs liveness and readiness logic for one service."""

    def __init__(
        self,
        *,
        service: str,
        version: str,
        checks: Mapping[str, Check],
        timeout_seconds: float = 2.0,
    ) -> None:
        self._service = service
        self._version = version
        self._checks = dict(checks)
        self._timeout_seconds = timeout_seconds

    def liveness(self) -> LivenessResponse:
        """Return process liveness without touching dependencies."""

        return LivenessResponse(service=self._service, version=self._version)

    async def _run_check(self, name: str, check: Check) -> ComponentHealth:
        started = perf_counter()
        try:
            async with asyncio.timeout(self._timeout_seconds):
                await check()
        except TimeoutError:
            latency_ms = round((perf_counter() - started) * 1000, 2)
            logger.warning("health_check_failed", component=name, reason="timeout")
            return ComponentHealth(status="down", latency_ms=latency_ms, detail="timed out")
        except Exception as exc:
            latency_ms = round((perf_counter() - started) * 1000, 2)
            logger.warning(
                "health_check_failed",
                component=name,
                reason="error",
                error_type=type(exc).__name__,
            )
            return ComponentHealth(
                status="down",
                latency_ms=latency_ms,
                detail=f"check failed: {type(exc).__name__}",
            )
        latency_ms = round((perf_counter() - started) * 1000, 2)
        return ComponentHealth(status="up", latency_ms=latency_ms)

    async def readiness(self) -> ReadinessResponse:
        """Run every dependency check concurrently and aggregate the result."""

        results = await asyncio.gather(
            *(self._run_check(name, check) for name, check in self._checks.items())
        )
        checks = dict(zip(self._checks, results, strict=True))
        status: Literal["ready", "not_ready"] = (
            "ready" if all(result.status == "up" for result in checks.values()) else "not_ready"
        )
        return ReadinessResponse(
            status=status,
            service=self._service,
            version=self._version,
            checks=checks,
        )
