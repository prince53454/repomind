"""Live update infrastructure for RepoMind (SSE and WebSocket).

Events are published to a Redis pub/sub channel scoped to an organization. The
endpoints below subscribe to that channel and stream events to clients.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from redis.asyncio import Redis

router = APIRouter(tags=["live"])


def get_redis(request: Request) -> Redis:
    return request.app.state.redis  # type: ignore[no-any-return]


RedisDep = Annotated[Redis, Depends(get_redis)]


def _channel(organization_id: str) -> str:
    return f"repomind:live:{organization_id}"


async def _sse_generator(
    redis: Redis, organization_id: str, *, heartbeat_seconds: float = 15.0
) -> AsyncIterator[str]:
    pubsub = redis.pubsub()
    await pubsub.subscribe(_channel(organization_id))
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message is not None and message.get("type") == "message":
                data = message.get("data")
                if isinstance(data, (bytes, bytearray)):
                    data = data.decode("utf-8", errors="replace")
                yield f"data: {data}\n\n"
            else:
                yield ": heartbeat\n\n"
                await asyncio.sleep(heartbeat_seconds)
    finally:
        await pubsub.unsubscribe(_channel(organization_id))
        await pubsub.aclose()


@router.get("/live/{organization_id}/events", summary="SSE live updates")
async def sse_events(
    organization_id: str,
    redis: RedisDep,
) -> StreamingResponse:
    """Stream live organization events over Server-Sent Events."""
    return StreamingResponse(
        _sse_generator(redis, organization_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.websocket("/live/{organization_id}/ws")
async def websocket_events(websocket: WebSocket, organization_id: str) -> None:
    """Stream live organization events over a WebSocket connection."""
    await websocket.accept()
    redis: Redis = websocket.app.state.redis
    pubsub = redis.pubsub()
    await pubsub.subscribe(_channel(organization_id))
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message is not None and message.get("type") == "message":
                data = message.get("data")
                if isinstance(data, (bytes, bytearray)):
                    data = data.decode("utf-8", errors="replace")
                await websocket.send_text(data)
            else:
                await websocket.send_text(json.dumps({"type": "heartbeat"}))
                await asyncio.sleep(15.0)
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(_channel(organization_id))
        await pubsub.aclose()


async def publish_event(redis: Redis, organization_id: str, event: dict[str, object]) -> None:
    """Publish an event to an organization's live channel."""
    await redis.publish(_channel(organization_id), json.dumps(event))
