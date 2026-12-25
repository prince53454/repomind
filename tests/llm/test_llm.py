"""Tests for LLM integration layer."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path("packages/llm")))

from repomind_llm import (
    LLMGateway,
    ModelRegistry,
    ModelSpec,
    ProviderRegistry,
    SecretStore,
)
from repomind_llm.providers import OpenAIProvider
from repomind_llm.types import CompletionRequest, Message, ModelCapabilities, Role, Usage


class FakeProvider:
    name = "fake"

    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, request):
        self.calls += 1
        from repomind_llm.types import CompletionResponse

        return CompletionResponse(
            content="hello",
            usage=Usage(prompt_tokens=5, completion_tokens=3, total_tokens=8),
            model=request.model or "fake-model",
            provider="fake",
        )

    async def health_check(self) -> bool:
        return True


def test_provider_registry() -> None:
    reg = ProviderRegistry()
    p = FakeProvider()
    reg.register("fake", p)
    assert reg.get("fake") is p
    assert "fake" in reg.all()
    reg.remove("fake")
    assert reg.get("fake") is None


def test_model_registry() -> None:
    reg = ModelRegistry()
    spec = ModelSpec(
        id="fake-model",
        provider="fake",
        display_name="Fake",
        capabilities=ModelCapabilities(streaming=True, tool_calling=True),
        tasks=["planning", "code_generation"],
    )
    reg.register(spec)
    assert reg.get("fake-model") is spec
    assert len(reg.by_task("planning")) == 1


def test_gateway_complete() -> None:
    import asyncio

    providers = ProviderRegistry()
    fake = FakeProvider()
    providers.register("fake", fake)
    models = ModelRegistry()
    models.register(
        ModelSpec(id="fake-model", provider="fake", display_name="Fake", tasks=["planning"])
    )
    gw = LLMGateway(providers, models)
    req = CompletionRequest(messages=[Message(role=Role.USER, content="hi")], task="planning")
    resp = asyncio.run(gw.complete(req))
    assert resp.content == "hello"
    assert resp.usage.total_tokens == 8
    assert gw.usage.total_tokens() == 8
    assert gw.usage.total_cost() >= 0


def test_secret_store() -> None:
    store = SecretStore()
    store.set("openai_api_key", "sk-test-12345678")
    assert store.has("openai_api_key")
    assert store.get("openai_api_key") == "sk-test-12345678"
    masked = store.masked("openai_api_key")
    assert "sk-t" in masked or "*" in masked
    store.delete("openai_api_key")
    assert not store.has("openai_api_key")


def test_model_fallback() -> None:
    import asyncio

    providers = ProviderRegistry()
    bad = OpenAIProvider(api_key=None)  # not configured
    good = FakeProvider()
    providers.register("openai", bad)
    providers.register("fake", good)
    models = ModelRegistry()
    models.register(
        ModelSpec(id="gpt-4", provider="openai", display_name="GPT", tasks=["planning"])
    )
    models.register(
        ModelSpec(id="fake-model", provider="fake", display_name="Fake", tasks=["planning"])
    )
    gw = LLMGateway(providers, models, max_retries=1)
    req = CompletionRequest(messages=[Message(role=Role.USER, content="hi")], task="planning")
    resp = asyncio.run(gw.complete(req))
    # should fall back to fake
    assert resp.provider == "fake"


def test_health_checks() -> None:
    import asyncio

    providers = ProviderRegistry()
    fake = FakeProvider()
    providers.register("fake", fake)
    models = ModelRegistry()
    gw = LLMGateway(providers, models)
    results = asyncio.run(gw.health_checks())
    assert results.get("fake") is True


def test_cost_estimation() -> None:
    spec = ModelSpec(
        id="m", provider="p", display_name="M", cost_per_1k_prompt=0.01, cost_per_1k_completion=0.02
    )
    assert spec.cost_per_1k_prompt == 0.01
