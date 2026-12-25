"""Redaction of sensitive information."""

from __future__ import annotations

import re
from typing import Any

SENSITIVE_KEYS = {"api_key", "password", "token", "secret", "access_token", "private_key"}
SOURCE_CODE_KEYS = {"source_code", "file_content", "code"}


def redact_value(key: str, value: Any) -> Any:
    k = key.lower()
    if k in SENSITIVE_KEYS or "key" in k or "token" in k or "secret" in k or "password" in k:
        return "[REDACTED]"
    if k in SOURCE_CODE_KEYS:
        if isinstance(value, str) and len(value) > 200:
            return value[:50] + "...[REDACTED]..."
        return value
    if isinstance(value, dict):
        return redact_dict(value)
    if isinstance(value, list):
        return [redact_value("", v) if not isinstance(v, dict) else redact_dict(v) for v in value]
    return value


def redact_dict(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in data.items():
        out[k] = redact_value(k, v)
    return out


def redact_text(text: str) -> str:
    # redact common secret patterns
    text = re.sub(r"sk-[A-Za-z0-9]{20,}", "[REDACTED]", text)
    text = re.sub(r"ghp_[A-Za-z0-9]{36}", "[REDACTED]", text)
    return text
