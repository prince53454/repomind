"""Centralized exception handling for the RepoMind API.

Domain services raise subclasses of :class:`RepoMindError`; the FastAPI
exception handlers defined here translate them into consistent HTTP responses
with a correlation id.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette import status

from repomind_api.services import (
    ConflictError,
    IsolationError,
    NotFoundError,
    PermissionDeniedError,
    ServiceError,
)


class RepoMindError(Exception):
    """Base class for API-facing domain errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "repomind_error"

    def __init__(self, detail: str = "Request failed", *, code: str | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        if code is not None:
            self.code = code


class UnauthorizedError(RepoMindError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthorized"


class ForbiddenError(RepoMindError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class NotFoundApiError(RepoMindError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictApiError(RepoMindError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class RateLimitedError(RepoMindError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limited"


def _correlation_id(request: Request) -> str | None:
    return request.headers.get("x-request-id")


def _error_body(request: Request, *, code: str, detail: str) -> dict[str, Any]:
    body: dict[str, Any] = {"error": {"code": code, "message": detail}}
    rid = _correlation_id(request)
    if rid is not None:
        body["error"]["request_id"] = rid
    return body


async def repomind_error_handler(request: Request, exc: RepoMindError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body(request, code=exc.code, detail=exc.detail),
    )


async def service_error_handler(request: Request, exc: ServiceError) -> JSONResponse:
    if isinstance(exc, NotFoundError):
        status_code = status.HTTP_404_NOT_FOUND
        code = "not_found"
    elif isinstance(exc, IsolationError):
        status_code = status.HTTP_403_FORBIDDEN
        code = "isolation_violation"
    elif isinstance(exc, PermissionDeniedError):
        status_code = status.HTTP_403_FORBIDDEN
        code = "forbidden"
    elif isinstance(exc, ConflictError):
        status_code = status.HTTP_409_CONFLICT
        code = "conflict"
    else:
        status_code = status.HTTP_400_BAD_REQUEST
        code = "service_error"
    return JSONResponse(
        status_code=status_code,
        content=_error_body(request, code=code, detail=str(exc)),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_error_body(request, code="internal_error", detail="Internal server error"),
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RepoMindError, repomind_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(ServiceError, service_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)
