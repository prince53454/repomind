"""Server-Sent Events endpoint for real-time RepoMind events."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from repomind_api.auth import CurrentUser
from repomind_api.events import AgentEvent, bus

router = APIRouter(tags=["events"])

HEARTBEAT_SECONDS = 15


async def _stream(mission_id: uuid.UUID, last_event_id: uuid.UUID | None) -> AsyncIterator[str]:
    q = await bus.subscribe(mission_id)
    try:
        for ev in await bus.replay(mission_id, last_event_id):
            yield _format(ev)
        while True:
            try:
                ev = await asyncio.wait_for(q.get(), timeout=HEARTBEAT_SECONDS)  # type: ignore[arg-type]
            except TimeoutError:
                yield ": heartbeat\n\n"
                continue
            yield _format(ev)
    finally:
        await bus.unsubscribe(mission_id, q)


def _format(ev: AgentEvent) -> str:
    data = ev.model_dump_json()
    return f"id: {ev.event_id}\nevent: {ev.event_type}\ndata: {data}\n\n"


@router.get("/events/stream")
async def event_stream(
    request: Request,
    user: CurrentUser,
) -> StreamingResponse:
    mission_id = uuid.UUID(request.query_params["mission_id"])
    last_raw = request.headers.get("last-event-id") or request.query_params.get("lastEventId")
    last_event_id = uuid.UUID(last_raw) if last_raw else None
    gen = _stream(mission_id, last_event_id)
    return StreamingResponse(gen, media_type="text/event-stream")


@router.get("/events/recent")
async def recent_events(
    request: Request,
    user: CurrentUser,
) -> list[AgentEvent]:
    mission_id = uuid.UUID(request.query_params["mission_id"])
    limit = int(request.query_params.get("limit", "50"))
    limit = max(1, min(limit, 200))
    return await bus.recent(mission_id, limit)
