"""Real-time event bus for RepoMind agent operations.

Events are emitted from real backend work (ingestion, scans, tests, agents).
They are delivered over Server-Sent Events with replay support.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class AgentEvent(BaseModel):
    event_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    mission_id: uuid.UUID
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    event_type: str
    agent_id: str | None = None
    status: str = "info"
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: uuid.UUID = Field(default_factory=uuid.uuid4)


# Bounded per-mission event log for replay.
_MAX_LOG = 500
# Bounded subscriber queue for backpressure.
_QUEUE_SIZE = 256


@dataclass
class _MissionChannel:
    log: deque[AgentEvent] = field(default_factory=lambda: deque(maxlen=_MAX_LOG))
    subscribers: set[asyncio.Queue[AgentEvent | None]] = field(default_factory=set)


class EventBus:
    def __init__(self) -> None:
        self._channels: dict[uuid.UUID, _MissionChannel] = {}
        self._lock = asyncio.Lock()

    async def _channel(self, mission_id: uuid.UUID) -> _MissionChannel:
        async with self._lock:
            if mission_id not in self._channels:
                self._channels[mission_id] = _MissionChannel()
            return self._channels[mission_id]

    async def publish(self, event: AgentEvent) -> None:
        ch = await self._channel(event.mission_id)
        ch.log.append(event)
        dead: list[asyncio.Queue[AgentEvent | None]] = []
        for q in list(ch.subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                # Backpressure: drop oldest then push.
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    dead.append(q)
        for q in dead:
            ch.subscribers.discard(q)

    async def subscribe(self, mission_id: uuid.UUID) -> asyncio.Queue[AgentEvent | None]:
        ch = await self._channel(mission_id)
        q: asyncio.Queue[AgentEvent | None] = asyncio.Queue(maxsize=_QUEUE_SIZE)
        ch.subscribers.add(q)
        return q

    async def unsubscribe(self, mission_id: uuid.UUID, q: asyncio.Queue[AgentEvent | None]) -> None:
        ch = self._channels.get(mission_id)
        if ch is not None:
            ch.subscribers.discard(q)

    async def replay(self, mission_id: uuid.UUID, after: uuid.UUID | None) -> list[AgentEvent]:
        ch = self._channels.get(mission_id)
        if ch is None:
            return []
        events = list(ch.log)
        if after is None:
            return events
        # Return events after the given event_id.
        idx = 0
        for i, e in enumerate(events):
            if e.event_id == after:
                idx = i + 1
                break
        return events[idx:]

    async def recent(self, mission_id: uuid.UUID, limit: int = 50) -> list[AgentEvent]:
        ch = self._channels.get(mission_id)
        if ch is None:
            return []
        return list(ch.log)[-limit:]


# Singleton bus.
bus = EventBus()


async def emit(
    mission_id: uuid.UUID,
    event_type: str,
    summary: str,
    *,
    agent_id: str | None = None,
    status: str = "info",
    payload: dict[str, Any] | None = None,
    correlation_id: uuid.UUID | None = None,
) -> AgentEvent:
    event = AgentEvent(
        mission_id=mission_id,
        event_type=event_type,
        agent_id=agent_id,
        status=status,
        summary=summary,
        payload=payload or {},
        correlation_id=correlation_id or uuid.uuid4(),
    )
    await bus.publish(event)
    return event
