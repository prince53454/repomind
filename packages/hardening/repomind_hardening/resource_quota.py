"""Resource quotas."""

from __future__ import annotations

import threading
from typing import Any


class ResourceQuota:
    def __init__(self, limits: dict[str, float]) -> None:
        self.limits = limits
        self.usage: dict[str, float] = {k: 0.0 for k in limits}
        self._lock = threading.Lock()

    def acquire(self, resource: str, amount: float = 1.0) -> bool:
        with self._lock:
            if resource not in self.limits:
                return False
            if self.usage.get(resource, 0.0) + amount > self.limits[resource]:
                return False
            self.usage[resource] = self.usage.get(resource, 0.0) + amount
            return True

    def release(self, resource: str, amount: float = 1.0) -> None:
        with self._lock:
            if resource in self.usage:
                self.usage[resource] = max(0.0, self.usage[resource] - amount)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {"limits": dict(self.limits), "usage": dict(self.usage)}
