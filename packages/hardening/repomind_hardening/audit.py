"""Security audit trail."""

from __future__ import annotations

import json
import os
import time
from typing import Any


class AuditTrail:
    def __init__(self, path: str | None = None) -> None:
        self.path = path
        self.records: list[dict[str, Any]] = []
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    self.records = json.loads(f.read())
            except (OSError, json.JSONDecodeError):
                self.records = []

    def record(
        self,
        actor: str,
        action: str,
        target: str,
        metadata: dict[str, Any] | None = None,
        result: str = "success",
    ) -> dict[str, Any]:
        entry = {
            "timestamp": time.time(),
            "actor": actor,
            "action": action,
            "target": target,
            "metadata": metadata or {},
            "result": result,
        }
        self.records.append(entry)
        if self.path:
            try:
                with open(self.path, "w", encoding="utf-8") as f:
                    json.dump(self.records, f, indent=2)
            except OSError:
                pass
        return entry

    def query(self, actor: str | None = None, action: str | None = None) -> list[dict[str, Any]]:
        out = self.records
        if actor:
            out = [r for r in out if r["actor"] == actor]
        if action:
            out = [r for r in out if r["action"] == action]
        return out
