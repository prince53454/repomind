"""Access control policy."""

from __future__ import annotations

from typing import Any


class AccessPolicy:
    def __init__(self) -> None:
        self.roles: dict[str, set[str]] = {
            "admin": {"read", "write", "delete", "audit"},
            "operator": {"read", "write"},
            "viewer": {"read"},
        }
        self.user_roles: dict[str, str] = {}

    def assign(self, user: str, role: str) -> None:
        self.user_roles[user] = role

    def can(self, user: str, permission: str) -> bool:
        role = self.user_roles.get(user, "viewer")
        return permission in self.roles.get(role, set())

    def redact_for_role(self, user: str, data: dict[str, Any]) -> dict[str, Any]:
        if self.can(user, "audit"):
            return data
        # viewers cannot see sensitive fields
        out = dict(data)
        for key in ("secrets", "tokens", "source_code"):
            out.pop(key, None)
        return out
