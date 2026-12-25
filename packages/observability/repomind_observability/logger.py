"""Structured logging with redaction."""

from __future__ import annotations

import time
from typing import Any

from .redaction import redact_dict, redact_text


class StructuredLogger:
    def __init__(self, name: str = "repomind") -> None:
        self.name = name
        self.records: list[dict[str, Any]] = []

    def log(self, level: str, message: str, **fields: Any) -> dict[str, Any]:
        entry = {
            "timestamp": time.time(),
            "level": level,
            "logger": self.name,
            "message": redact_text(message),
            "fields": redact_dict(fields),
        }
        self.records.append(entry)
        return entry

    def info(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.log("info", message, **fields)

    def error(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.log("error", message, **fields)

    def warning(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.log("warning", message, **fields)

    def export(self) -> list[dict[str, Any]]:
        return list(self.records)
