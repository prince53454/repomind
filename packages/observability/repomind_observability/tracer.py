"""OpenTelemetry-compatible tracing (in-memory)."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from .redaction import redact_dict


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None
    name: str
    start_time: float
    end_time: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    events: list[dict[str, Any]] = field(default_factory=list)


class Tracer:
    def __init__(self) -> None:
        self.spans: list[Span] = []
        self._current: list[str] = []

    def start_span(
        self, name: str, attributes: dict[str, Any] | None = None, parent_id: str | None = None
    ) -> Span:
        trace_id = self._current_trace_id()
        span = Span(
            trace_id=trace_id,
            span_id=str(uuid.uuid4()),
            parent_id=parent_id or (self._current[-1] if self._current else None),
            name=name,
            start_time=time.time(),
            attributes=redact_dict(attributes or {}),
        )
        self.spans.append(span)
        return span

    def _current_trace_id(self) -> str:
        if self.spans and self._current:
            for s in reversed(self.spans):
                if s.span_id == self._current[-1]:
                    return s.trace_id
        return str(uuid.uuid4())

    def end_span(self, span: Span, status: str = "ok") -> None:
        span.end_time = time.time()
        span.status = status

    @contextmanager
    def span(self, name: str, attributes: dict[str, Any] | None = None) -> Iterator[Span]:
        span = self.start_span(name, attributes)
        self._current.append(span.span_id)
        try:
            yield span
        except Exception as exc:
            span.status = "error"
            span.events.append({"name": "exception", "message": str(exc)})
            raise
        finally:
            self.end_span(span, status=span.status)
            self._current.pop()

    def add_event(self, span: Span, name: str, attributes: dict[str, Any] | None = None) -> None:
        span.events.append(
            {"name": name, "attributes": redact_dict(attributes or {}), "time": time.time()}
        )

    def export(self) -> list[dict[str, Any]]:
        return [
            {
                "trace_id": s.trace_id,
                "span_id": s.span_id,
                "parent_id": s.parent_id,
                "name": s.name,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "duration_ms": ((s.end_time - s.start_time) * 1000) if s.end_time else None,
                "attributes": s.attributes,
                "status": s.status,
                "events": s.events,
            }
            for s in self.spans
        ]

    def clear(self) -> None:
        self.spans.clear()
        self._current.clear()
