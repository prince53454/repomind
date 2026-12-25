"""Backup and recovery."""

from __future__ import annotations

import json
import os
import time
from typing import Any


class BackupManager:
    def __init__(self, backup_dir: str) -> None:
        self.backup_dir = backup_dir
        os.makedirs(backup_dir, exist_ok=True)

    def backup(self, name: str, data: Any) -> str:
        ts = int(time.time())
        filename = f"{name}_{ts}.json"
        path = os.path.join(self.backup_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
        return path

    def list_backups(self, name: str) -> list[str]:
        out = []
        for fn in os.listdir(self.backup_dir):
            if fn.startswith(name + "_") and fn.endswith(".json"):
                out.append(os.path.join(self.backup_dir, fn))
        return sorted(out)

    def restore(self, path: str) -> Any:
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def latest(self, name: str) -> str | None:
        backups = self.list_backups(name)
        return backups[-1] if backups else None
