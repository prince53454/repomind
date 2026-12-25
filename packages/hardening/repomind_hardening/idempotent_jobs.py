"""Idempotent background jobs."""

from __future__ import annotations

import hashlib
import time
from typing import Any


class IdempotentJobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}

    def key_for(self, name: str, payload: Any) -> str:
        return hashlib.sha256(f"{name}:{payload!r}".encode()).hexdigest()

    def submit(self, name: str, payload: Any) -> str:
        key = self.key_for(name, payload)
        if key in self._jobs:
            return key
        self._jobs[key] = {
            "name": name,
            "payload": payload,
            "status": "pending",
            "created_at": time.time(),
            "result": None,
        }
        return key

    def start(self, key: str) -> bool:
        job = self._jobs.get(key)
        if job is None or job["status"] not in ("pending",):
            return False
        job["status"] = "running"
        return True

    def complete(self, key: str, result: Any = None) -> None:
        job = self._jobs.get(key)
        if job:
            job["status"] = "completed"
            job["result"] = result

    def fail(self, key: str, error: str) -> None:
        job = self._jobs.get(key)
        if job:
            job["status"] = "failed"
            job["error"] = error

    def get(self, key: str) -> dict[str, Any] | None:
        return self._jobs.get(key)

    def is_duplicate(self, name: str, payload: Any) -> bool:
        key = self.key_for(name, payload)
        return key in self._jobs
