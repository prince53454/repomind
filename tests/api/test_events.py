"""Tests for the real-time event bus and SSE endpoint."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient

from repomind_api.events import bus, emit
from repomind_api.main import create_app
from repomind_core.config import Settings


def _test_settings() -> Settings:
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
def app_client():
    import os

    os.environ["REPOMIND_AUTH_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes!!"
    from repomind_core.config import get_settings

    get_settings.cache_clear()
    app = create_app(_test_settings())
    with TestClient(app) as client:
        yield client


def test_emit_and_recent():
    async def _run():
        mission = uuid.uuid4()
        await emit(mission, "mission.started", "started", status="running")
        ev = await emit(mission, "mission.progress", "progress", status="running")
        recent = await bus.recent(mission, limit=10)
        assert len(recent) == 2
        replayed = await bus.replay(mission, ev.event_id)
        # replay after last event should be empty
        assert replayed == []
        return mission, ev

    mission, _ev = asyncio.run(_run())
    assert mission is not None


def test_duplicate_event_handling():
    async def _run():
        mission = uuid.uuid4()
        ev = await emit(mission, "mission.started", "started", status="running")
        # publishing same event again should append (bus does not dedupe publish);
        # subscriber dedupe is by event_id on frontend. Bus log keeps both.
        await bus.publish(ev)
        recent = await bus.recent(mission)
        assert len(recent) == 2

    asyncio.run(_run())


def test_replay_after_event_id():
    async def _run():
        mission = uuid.uuid4()
        e1 = await emit(mission, "mission.started", "started")
        e2 = await emit(mission, "mission.progress", "progress")
        replayed = await bus.replay(mission, e1.event_id)
        assert [e.event_id for e in replayed] == [e2.event_id]

    asyncio.run(_run())


def test_sse_requires_auth(app_client):
    mission = uuid.uuid4()
    response = app_client.get(f"/api/v1/events/stream?mission_id={mission}")
    # Without auth, should be 401 or 403
    assert response.status_code in (401, 403, 422)


def test_recent_endpoint_requires_auth(app_client):
    mission = uuid.uuid4()
    response = app_client.get(f"/api/v1/events/recent?mission_id={mission}")
    assert response.status_code in (401, 403, 422)
