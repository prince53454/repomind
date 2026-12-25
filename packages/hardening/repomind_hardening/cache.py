"""Cache invalidation."""

from __future__ import annotations

import time
from typing import Any


class CacheInvalidator:
    def __init__(self) -> None:
        self._cache: dict[str, tuple[Any, float]] = {}
        self._tags: dict[str, set[str]] = {}

    def set(
        self, key: str, value: Any, ttl: float | None = None, tags: list[str] | None = None
    ) -> None:
        expires = time.time() + ttl if ttl else float("inf")
        self._cache[key] = (value, expires)
        for tag in tags or []:
            self._tags.setdefault(tag, set()).add(key)

    def get(self, key: str) -> Any | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        value, expires = entry
        if time.time() > expires:
            del self._cache[key]
            return None
        return value

    def invalidate(self, key: str) -> bool:
        if key in self._cache:
            del self._cache[key]
            return True
        return False

    def invalidate_tag(self, tag: str) -> int:
        keys = self._tags.pop(tag, set())
        count = 0
        for key in keys:
            if key in self._cache:
                del self._cache[key]
                count += 1
        return count

    def invalidate_all(self) -> int:
        n = len(self._cache)
        self._cache.clear()
        self._tags.clear()
        return n
