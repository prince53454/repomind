"""Memory store."""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import time
from pathlib import Path

from .schemas import MemoryItem, MemoryKind


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in text.split() if t.strip()]


def _cosine(a: str, b: str) -> float:
    ta = _tokenize(a)
    tb = _tokenize(b)
    if not ta or not tb:
        return 0.0
    va: dict[str, int] = {}
    vb: dict[str, int] = {}
    for t in ta:
        va[t] = va.get(t, 0) + 1
    for t in tb:
        vb[t] = vb.get(t, 0) + 1
    keys = set(va) | set(vb)
    dot = sum(va.get(k, 0) * vb.get(k, 0) for k in keys)
    na = math.sqrt(sum(v * v for v in va.values()))
    nb = math.sqrt(sum(v * v for v in vb.values()))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class MemoryStore:
    def __init__(self, persist_path: str | None = None) -> None:
        self._items: dict[str, MemoryItem] = {}
        self.persist_path = persist_path
        if persist_path and os.path.exists(persist_path):
            self._load()

    def _load(self) -> None:
        try:
            data = json.loads(Path(self.persist_path).read_text(encoding="utf-8"))  # type: ignore[arg-type]
            for d in data:
                item = MemoryItem.from_dict(d)
                self._items[item.id] = item
        except (OSError, json.JSONDecodeError):
            pass

    def _save(self) -> None:
        if self.persist_path:
            with contextlib.suppress(OSError):
                Path(self.persist_path).write_text(
                    json.dumps([json.loads(i.to_json()) for i in self._items.values()]),
                    encoding="utf-8",
                )

    def _new_id(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def add(self, item: MemoryItem) -> MemoryItem:
        if not item.id:
            item.id = self._new_id(item.content)
        if not item.created_at:
            item.created_at = time.time()
        # dedup: if very similar content exists, mark new as superseding? We'll just store; dedup method handles.  # noqa: E501
        self._items[item.id] = item
        self._save()
        return item

    def get(self, item_id: str) -> MemoryItem | None:
        return self._items.get(item_id)

    def delete(self, item_id: str) -> bool:
        if item_id in self._items:
            del self._items[item_id]
            self._save()
            return True
        return False

    def invalidate(self, item_id: str, reason: str = "") -> bool:
        item = self._items.get(item_id)
        if item is None:
            return False
        item.invalidated = True
        item.kind = MemoryKind.OUTDATED
        self._save()
        return True

    def expire_old(self, now: float | None = None) -> int:
        now = now or time.time()
        count = 0
        for item in list(self._items.values()):
            if item.expires_at is not None and item.expires_at < now:
                item.invalidated = True
                item.kind = MemoryKind.OUTDATED
                count += 1
        self._save()
        return count

    def commit_aware_invalidate(self, current_commit: str, repository_id: str | None = None) -> int:
        count = 0
        for item in list(self._items.values()):
            if repository_id and item.repository_id and item.repository_id != repository_id:
                continue
            if item.provenance.commit_sha and item.provenance.commit_sha != current_commit:
                # mark as hypothesis/outdated (not auto-true)
                if item.kind == MemoryKind.FACT:
                    item.kind = MemoryKind.HYPOTHESIS
                item.invalidated = False
                count += 1
        self._save()
        return count

    def deduplicate(self, threshold: float = 0.9) -> int:
        items = list(self._items.values())
        removed = 0
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if items[j].id not in self._items:
                    continue
                if items[i].id not in self._items:
                    continue
                if _cosine(items[i].content, items[j].content) >= threshold:
                    # keep newer, remove older duplicate
                    if items[i].created_at >= items[j].created_at:
                        del self._items[items[j].id]
                    else:
                        del self._items[items[i].id]
                    removed += 1
        self._save()
        return removed

    def detect_contradictions(self) -> list[tuple[str, str]]:
        items = list(self._items.values())
        pairs: list[tuple[str, str]] = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                # simple contradiction heuristic: high similarity but opposite polarity words
                sim = _cosine(items[i].content, items[j].content)
                if sim > 0.5:
                    a = items[i].content.lower()
                    b = items[j].content.lower()
                    if ("not " in a) != ("not " in b) or ("no " in a) != ("no " in b):
                        pairs.append((items[i].id, items[j].id))
        return pairs

    def retrieve(
        self,
        query: str,
        category: str | None = None,
        top_k: int = 5,
        include_outdated: bool = False,
    ) -> list[MemoryItem]:
        candidates = [it for it in self._items.values() if not it.invalidated or include_outdated]
        if category:
            candidates = [it for it in candidates if it.category == category]
        if not include_outdated:
            candidates = [it for it in candidates if it.kind != MemoryKind.OUTDATED]
        scored = sorted(candidates, key=lambda it: _cosine(query, it.content), reverse=True)
        return scored[:top_k]

    def list_all(self, category: str | None = None) -> list[MemoryItem]:
        items = list(self._items.values())
        if category:
            items = [it for it in items if it.category == category]
        return items

    def clear(self, category: str | None = None) -> int:
        if category is None:
            n = len(self._items)
            self._items.clear()
            self._save()
            return n
        to_remove = [iid for iid, it in self._items.items() if it.category == category]
        for iid in to_remove:
            del self._items[iid]
        self._save()
        return len(to_remove)
