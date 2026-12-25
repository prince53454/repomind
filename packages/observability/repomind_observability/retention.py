"""Retention policy."""

from __future__ import annotations

import time
from typing import Any


class RetentionPolicy:
    def __init__(self, max_age_seconds: float = 86400 * 30, max_records: int = 10000) -> None:
        self.max_age_seconds = max_age_seconds
        self.max_records = max_records

    def apply(self, records: list[Any], ts_field: str = "timestamp") -> list[Any]:
        now = time.time()
        filtered = [
            r for r in records if now - getattr_or_dict(r, ts_field) <= self.max_age_seconds
        ]
        if len(filtered) > self.max_records:
            filtered = filtered[-self.max_records :]
        return filtered


def getattr_or_dict(obj: Any, field: str) -> float:
    if isinstance(obj, dict):
        return float(obj.get(field, 0))
    return float(getattr(obj, field, 0))
