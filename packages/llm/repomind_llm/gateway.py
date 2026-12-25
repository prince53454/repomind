"""LLM gateway with selection, fallback, retry, and tracking."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from typing import Any

from .registry import ModelRegistry, ProviderRegistry
from .secrets import SecretStore
from .types import CompletionRequest, CompletionResponse, ModelSpec, Usage


class UsageTracker:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def record(
        self, model: str, provider: str, usage: Usage, latency_ms: float, cost: float
    ) -> None:
        self.records.append(
            {
                "model": model,
                "provider": provider,
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "total_tokens": usage.total_tokens,
                "latency_ms": latency_ms,
                "cost": cost,
            }
        )

    def total_tokens(self) -> int:
        return sum(r["total_tokens"] for r in self.records)

    def total_cost(self) -> float:
        return sum(r["cost"] for r in self.records)


class LLMGateway:
    def __init__(
        self,
        provider_registry: ProviderRegistry,
        model_registry: ModelRegistry,
        secrets: SecretStore | None = None,
        max_retries: int = 3,
        default_timeout: float = 60.0,
    ) -> None:
        self.providers = provider_registry
        self.models = model_registry
        self.secrets = secrets or SecretStore()
        self.max_retries = max_retries
        self.default_timeout = default_timeout
        self.usage = UsageTracker()

    def select_model(self, request: CompletionRequest) -> ModelSpec | None:
        # explicit model
        if request.model:
            spec = self.models.get(request.model)
            if spec:
                return spec
        # by task
        if request.task:
            candidates = self.models.by_task(request.task)
            # filter healthy providers
            healthy = []
            for spec in candidates:
                provider = self.providers.get(spec.provider)
                if provider is not None:
                    healthy.append(spec)
            if healthy:
                return healthy[0]
        # fallback: first model
        all_models = self.models.all()
        return all_models[0] if all_models else None

    def _cost(self, spec: ModelSpec, usage: Usage) -> float:
        prompt_cost = (usage.prompt_tokens / 1000.0) * spec.cost_per_1k_prompt
        comp_cost = (usage.completion_tokens / 1000.0) * spec.cost_per_1k_completion
        return prompt_cost + comp_cost

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        model_spec = self.select_model(request)
        if model_spec is None:
            raise RuntimeError("No model available")
        # fallback chain: try selected then other models with same task
        fallbacks = [model_spec]
        if request.task:
            others = [m for m in self.models.by_task(request.task) if m.id != model_spec.id]
            fallbacks.extend(others)
        # also any model as last resort
        all_models = [m for m in self.models.all() if m not in fallbacks]
        fallbacks.extend(all_models)

        last_error: Exception | None = None
        for spec in fallbacks:
            provider = self.providers.get(spec.provider)
            if provider is None:
                continue
            # never silently switch: record fallback in response metadata
            for attempt in range(self.max_retries):
                try:
                    req = CompletionRequest(**{**request.__dict__, "model": spec.id})
                    req.timeout = request.timeout or self.default_timeout
                    start = time.perf_counter()
                    resp = await provider.complete(req)
                    latency = (time.perf_counter() - start) * 1000
                    cost = self._cost(spec, resp.usage)
                    self.usage.record(spec.id, spec.provider, resp.usage, latency, cost)
                    resp.model = spec.id
                    resp.provider = spec.provider
                    if spec.id != (model_spec.id if model_spec else None):
                        # mark fallback
                        if resp.raw is None:
                            resp.raw = {}
                        if isinstance(resp.raw, dict):
                            resp.raw["_fallback"] = True
                            resp.raw["_original_model"] = model_spec.id if model_spec else None
                    return resp
                except Exception as exc:
                    last_error = exc
                    # rate limit handling: backoff
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
        raise last_error or RuntimeError("All providers failed")

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        resp = await self.complete(request)
        if resp.content:
            yield resp.content

    async def health_checks(self) -> dict[str, bool]:
        results: dict[str, bool] = {}
        for name in self.providers.all():
            provider = self.providers.get(name)
            if provider is None:
                continue
            try:
                results[name] = await provider.health_check()
            except Exception:
                results[name] = False
        return results

    def available_models(self) -> list[ModelSpec]:
        return self.models.all()
