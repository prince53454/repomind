"""Memory extraction from text."""

from __future__ import annotations

import json
import time

from repomind_llm import CompletionRequest, LLMGateway, Message, Role

from .schemas import MemoryItem, MemoryKind, MemoryProvenance
from .store import MemoryStore

EXTRACT_PROMPT = """You are the RepoMind Memory Extractor.

Extract durable engineering memories from the provided text.
Each memory has a category and a kind:
- kind: "fact" (verified), "hypothesis" (unverified), or "outdated".
Categories: architecture, symbols, dependencies, investigations,
root_causes, accepted_patches, rejected_patches, test_outcomes,
preferences, conventions.

Return ONLY JSON: {"memories": [{"category": string, "content": string,
"kind": "fact"|"hypothesis"|"outdated", "tags": [string]}]}
"""


class MemoryExtractor:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    async def extract(
        self,
        text: str,
        repository_id: str | None = None,
        commit_sha: str | None = None,
        source: str = "",
    ) -> list[MemoryItem]:
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=EXTRACT_PROMPT),
                Message(role=Role.USER, content=text),
            ],
            task="code_analysis",
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        resp = await self.gateway.complete(req)
        content = resp.content or "{}"
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            data = json.loads(content[start : end + 1]) if start >= 0 else {}
        items: list[MemoryItem] = []
        for m in data.get("memories", []):
            kind = m.get("kind", MemoryKind.FACT)
            if kind not in (MemoryKind.FACT, MemoryKind.HYPOTHESIS, MemoryKind.OUTDATED):
                kind = MemoryKind.HYPOTHESIS
            item = MemoryItem(
                id="",
                category=m.get("category", "investigations"),
                content=m.get("content", ""),
                kind=kind,
                provenance=MemoryProvenance(source=source, commit_sha=commit_sha),
                tags=m.get("tags", []),
                created_at=time.time(),
                repository_id=repository_id,
            )
            items.append(item)
        return items

    def extract_and_store(
        self,
        store: MemoryStore,
        text: str,
        repository_id: str | None = None,
        commit_sha: str | None = None,
        source: str = "",
    ) -> list[MemoryItem]:
        import asyncio

        items = asyncio.run(
            self.extract(text, repository_id=repository_id, commit_sha=commit_sha, source=source)
        )
        for it in items:
            store.add(it)
        return items
