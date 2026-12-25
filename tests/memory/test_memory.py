"""Tests for persistent engineering memory."""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path("packages/memory")))
sys.path.insert(0, str(Path("packages/llm")))

from repomind_llm import LLMGateway, ModelRegistry, ModelSpec, ProviderRegistry
from repomind_llm.types import CompletionRequest, CompletionResponse, Usage
from repomind_memory import (
    MemoryCategory,
    MemoryExtractor,
    MemoryItem,
    MemoryKind,
    MemoryProvenance,
    MemoryStore,
    memory_recall,
    memory_relevance,
)


class FakeProvider:
    name = "fake"

    def __init__(self, payload: dict) -> None:
        self.payload = payload

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        return CompletionResponse(
            content=json.dumps(self.payload),
            model="fake",
            provider="fake",
            usage=Usage(total_tokens=5),
        )

    async def health_check(self) -> bool:
        return True


def _gateway(payload: dict) -> LLMGateway:
    providers = ProviderRegistry()
    providers.register("fake", FakeProvider(payload))
    models = ModelRegistry()
    models.register(
        ModelSpec(id="fake", provider="fake", display_name="Fake", tasks=["code_analysis"])
    )
    return LLMGateway(providers, models)


def test_add_and_retrieve() -> None:
    store = MemoryStore()
    store.add(
        MemoryItem(
            id="",
            category=MemoryCategory.ARCHITECTURE,
            content="Auth uses JWT tokens",
            kind=MemoryKind.FACT,
        )
    )
    res = store.retrieve("JWT authentication")
    assert len(res) >= 1
    assert "JWT" in res[0].content


def test_dedup() -> None:
    store = MemoryStore()
    store.add(
        MemoryItem(
            id="a",
            category=MemoryCategory.SYMBOLS,
            content="foo function handles login",
            kind=MemoryKind.FACT,
        )
    )
    store.add(
        MemoryItem(
            id="b",
            category=MemoryCategory.SYMBOLS,
            content="foo function handles login",
            kind=MemoryKind.FACT,
        )
    )
    removed = store.deduplicate(threshold=0.9)
    assert removed >= 1
    assert len(store.list_all()) == 1


def test_invalidation() -> None:
    store = MemoryStore()
    item = store.add(
        MemoryItem(
            id="x", category=MemoryCategory.ROOT_CAUSES, content="null deref", kind=MemoryKind.FACT
        )
    )
    assert store.invalidate(item.id) is True
    assert store.get(item.id).kind == MemoryKind.OUTDATED
    assert store.get(item.id).invalidated is True


def test_deletion() -> None:
    store = MemoryStore()
    item = store.add(
        MemoryItem(
            id="y", category=MemoryCategory.PREFERENCES, content="prefer tabs", kind=MemoryKind.FACT
        )
    )
    assert store.delete(item.id) is True
    assert store.get(item.id) is None


def test_expiration() -> None:
    store = MemoryStore()
    item = MemoryItem(
        id="z",
        category=MemoryCategory.TEST_OUTCOMES,
        content="old result",
        kind=MemoryKind.FACT,
        expires_at=time.time() - 10,
    )
    store.add(item)
    count = store.expire_old()
    assert count == 1
    assert store.get("z").kind == MemoryKind.OUTDATED


def test_commit_aware() -> None:
    store = MemoryStore()
    store.add(
        MemoryItem(
            id="c1",
            category=MemoryCategory.ROOT_CAUSES,
            content="root cause A",
            kind=MemoryKind.FACT,
            provenance=MemoryProvenance(commit_sha="old"),
        )
    )
    changed = store.commit_aware_invalidate("new", repository_id=None)
    assert changed == 1
    assert store.get("c1").kind == MemoryKind.HYPOTHESIS


def test_contradiction() -> None:
    store = MemoryStore()
    store.add(
        MemoryItem(
            id="p1",
            category=MemoryCategory.ARCHITECTURE,
            content="the module is thread safe",
            kind=MemoryKind.FACT,
        )
    )
    store.add(
        MemoryItem(
            id="p2",
            category=MemoryCategory.ARCHITECTURE,
            content="the module is not thread safe",
            kind=MemoryKind.FACT,
        )
    )
    pairs = store.detect_contradictions()
    assert len(pairs) >= 1


def test_extractor() -> None:
    payload = {
        "memories": [
            {
                "category": "architecture",
                "content": "Uses PostgreSQL",
                "kind": "fact",
                "tags": ["db"],
            }
        ]
    }
    gw = _gateway(payload)
    extractor = MemoryExtractor(gw)
    store = MemoryStore()
    items = extractor.extract_and_store(
        store, "Repo uses Postgres", repository_id="r1", commit_sha="abc", source="test"
    )
    assert len(items) == 1
    assert store.list_all()[0].content == "Uses PostgreSQL"


def test_metrics() -> None:
    store = MemoryStore()
    item = store.add(
        MemoryItem(
            id="m1",
            category=MemoryCategory.SYMBOLS,
            content="foo handles auth",
            kind=MemoryKind.FACT,
        )
    )
    r = memory_recall(store, {item.id}, "auth foo", top_k=5)
    assert r == 1.0
    rel = memory_relevance(store, "auth foo", top_k=5)
    assert 0.0 <= rel <= 1.0


def test_persistence() -> None:
    with tempfile.TemporaryDirectory() as d:
        path = str(Path(d) / "mem.json")
        store = MemoryStore(persist_path=path)
        store.add(
            MemoryItem(
                id="p",
                category=MemoryCategory.CONVENTIONS,
                content="use black",
                kind=MemoryKind.FACT,
            )
        )
        # new store loads
        store2 = MemoryStore(persist_path=path)
        assert store2.get("p") is not None
