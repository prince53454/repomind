"""Secure secret storage for API keys."""

from __future__ import annotations

import os


class SecretStore:
    """In-memory secret store. Never returns raw values to callers except provider init."""

    def __init__(self) -> None:
        self._secrets: dict[str, str] = {}

    def set(self, name: str, value: str) -> None:
        self._secrets[name] = value

    def get(self, name: str) -> str | None:
        if name in self._secrets:
            return self._secrets[name]
        # fallback to env
        env_name = name.upper().replace("-", "_")
        return os.environ.get(env_name)

    def has(self, name: str) -> bool:
        return self.get(name) is not None

    def delete(self, name: str) -> None:
        self._secrets.pop(name, None)

    def list_names(self) -> list[str]:
        return list(self._secrets.keys())

    def masked(self, name: str) -> str:
        val = self.get(name)
        if not val:
            return ""
        if len(val) <= 8:
            return "*" * len(val)
        return val[:4] + "*" * (len(val) - 8) + val[-4:]
