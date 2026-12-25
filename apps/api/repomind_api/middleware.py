"""ASGI request context middleware: request IDs, access logs and cleanup."""

from __future__ import annotations

from string import ascii_letters, digits
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from repomind_core.logging import (
    bind_request_context,
    clear_request_context,
    get_logger,
)

logger = get_logger("repomind.api.http")

_MAX_REQUEST_ID_LENGTH = 128
_SAFE_REQUEST_ID_CHARS = frozenset(ascii_letters + digits + "-._")


def resolve_request_id(header_value: str | None) -> str:
    """Accept a short, safe caller request ID or generate a new one."""

    if (
        header_value
        and len(header_value) <= _MAX_REQUEST_ID_LENGTH
        and all(char in _SAFE_REQUEST_ID_CHARS for char in header_value)
    ):
        return header_value
    return uuid4().hex


class RequestContextMiddleware:
    """Attach a request ID, log completion once and clear log context."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = resolve_request_id(Headers(scope=scope).get("x-request-id"))
        bind_request_context(request_id)
        started = perf_counter()
        status_code = 500

        async def send_with_context(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_context)
        finally:
            duration_ms = round((perf_counter() - started) * 1000, 2)
            logger.info(
                "http_request_completed",
                method=scope.get("method"),
                path=scope.get("path"),
                status_code=status_code,
                duration_ms=duration_ms,
            )
            clear_request_context()
