"""Centralized structured logging for every RepoMind process."""

from __future__ import annotations

import logging
import sys
from typing import Any, TextIO, cast

import structlog
from structlog.types import EventDict, Processor, WrappedLogger

REDACTED = "[redacted]"

_SENSITIVE_KEYS = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "cookie",
        "database_url",
        "password",
        "passwd",
        "proxy_authorization",
        "redis_url",
        "refresh_token",
        "secret",
        "set-cookie",
        "token",
        "x-api-key",
    }
)

_QUIET_LOGGERS = (
    "httpx",
    "httpcore",
    "sqlalchemy.engine",
)

_MANAGED_LOGGERS = (
    "celery",
    "celery.app.trace",
    "celery.worker",
    "uvicorn",
    "uvicorn.access",
    "uvicorn.error",
)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[Any, Any] = {}
        for key, item in value.items():
            if isinstance(key, str) and key.lower() in _SENSITIVE_KEYS:
                redacted[key] = REDACTED
            else:
                redacted[key] = _redact(item)
        return redacted
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact(item) for item in value)
    return value


def _redact_secrets(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    redacted: dict[str, Any] = {}
    for key, value in event_dict.items():
        if key.lower() in _SENSITIVE_KEYS:
            redacted[key] = REDACTED
        else:
            redacted[key] = _redact(value)
    return redacted


def _service_processor(service: str) -> Processor:
    def add_service(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
        event_dict.setdefault("service", service)
        return event_dict

    return add_service


def configure_logging(
    *,
    level: str = "INFO",
    json_logs: bool = True,
    service: str = "repomind",
    stream: TextIO | None = None,
) -> None:
    """Configure stdlib and structlog output with one shared formatter.

    Every log line carries the service name. Sensitive keys are redacted after
    the caller's event data is merged and before rendering.
    """

    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        _service_processor(service),
        _redact_secrets,
    ]

    renderer: Processor
    if json_logs:
        renderer = structlog.processors.JSONRenderer(sort_keys=True)
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=False)

    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
        foreign_pre_chain=shared_processors,
    )
    handler = logging.StreamHandler(stream if stream is not None else sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())

    for logger_name in _MANAGED_LOGGERS:
        logger = logging.getLogger(logger_name)
        logger.handlers.clear()
        logger.propagate = True
    for logger_name in _QUIET_LOGGERS:
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    structlog.configure(
        processors=[*shared_processors, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "repomind") -> structlog.stdlib.BoundLogger:
    """Return a structlog logger bound to the configured pipeline."""

    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))


def bind_request_context(request_id: str) -> None:
    """Bind the request ID for structured logs in the current task."""

    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)


def clear_request_context() -> None:
    """Clear request-scoped log context at the end of a request."""

    structlog.contextvars.clear_contextvars()
