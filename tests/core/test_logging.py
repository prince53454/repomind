"""Structured logging tests for JSON output, context and redaction."""

from __future__ import annotations

import json
from collections.abc import Iterator
from io import StringIO
from typing import Any

import pytest

from repomind_core.logging import (
    REDACTED,
    bind_request_context,
    clear_request_context,
    configure_logging,
    get_logger,
)


@pytest.fixture(autouse=True)
def _restore_logging() -> Iterator[None]:
    yield
    configure_logging(level="INFO", json_logs=True, service="test")


def test_json_logs_include_context_and_redact_sensitive_values() -> None:
    stream = StringIO()
    configure_logging(level="INFO", json_logs=True, service="api-test", stream=stream)
    bind_request_context("req-123")
    try:
        get_logger("test.logger").info(
            "request_failed",
            authorization="Bearer top-secret-token",
            nested={"password": "canary-password", "safe": "ok"},
            status_code=500,
        )
    finally:
        clear_request_context()

    output = stream.getvalue()
    payload: dict[str, Any] = json.loads(output.strip().splitlines()[-1])

    assert payload["service"] == "api-test"
    assert payload["event"] == "request_failed"
    assert payload["level"] == "info"
    assert payload["request_id"] == "req-123"
    assert payload["status_code"] == 500
    assert payload["authorization"] == REDACTED
    assert payload["nested"] == {"password": REDACTED, "safe": "ok"}
    assert "top-secret-token" not in output
    assert "canary-password" not in output
