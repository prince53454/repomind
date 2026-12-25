"""Provider and model registries."""

from __future__ import annotations

from .providers import BaseProvider
from .types import ModelSpec


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, BaseProvider] = {}

    def register(self, name: str, provider: BaseProvider) -> None:
        self._providers[name] = provider

    def get(self, name: str) -> BaseProvider | None:
        return self._providers.get(name)

    def all(self) -> list[str]:
        return list(self._providers.keys())

    def remove(self, name: str) -> None:
        self._providers.pop(name, None)


class ModelRegistry:
    def __init__(self) -> None:
        self._models: dict[str, ModelSpec] = {}

    def register(self, spec: ModelSpec) -> None:
        self._models[spec.id] = spec

    def get(self, model_id: str) -> ModelSpec | None:
        return self._models.get(model_id)

    def all(self) -> list[ModelSpec]:
        return list(self._models.values())

    def by_task(self, task: str) -> list[ModelSpec]:
        return [m for m in self._models.values() if task in m.tasks]

    def by_provider(self, provider: str) -> list[ModelSpec]:
        return [m for m in self._models.values() if m.provider == provider]
