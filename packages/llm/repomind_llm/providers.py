"""LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .types import CompletionRequest, CompletionResponse, ToolCall, Usage


class BaseProvider(ABC):
    name: str = "base"

    def __init__(
        self, api_key: str | None = None, base_url: str | None = None, timeout: float = 60.0
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout

    @abstractmethod
    async def complete(self, request: CompletionRequest) -> CompletionResponse: ...

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        # default: yield full content
        resp = await self.complete(request)
        if resp.content:
            yield resp.content

    async def health_check(self) -> bool:
        return True

    def supports(self, capability: str) -> bool:
        return True


class OpenAIProvider(BaseProvider):
    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 60.0,
    ) -> None:
        super().__init__(api_key=api_key, base_url=base_url, timeout=timeout)

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        if not self.api_key:
            raise RuntimeError("OpenAI API key not configured")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload: dict[str, Any] = {
            "model": request.model or "gpt-4o-mini",
            "messages": [{"role": m.role.value, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if request.tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in request.tools
            ]
        if request.response_format:
            payload["response_format"] = request.response_format
        async with httpx.AsyncClient(timeout=request.timeout or self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", headers=headers, json=payload
            )
            resp.raise_for_status()
            data = resp.json()
        choice = data["choices"][0]
        msg = choice["message"]
        tool_calls = []
        for tc in msg.get("tool_calls", []) or []:
            import json as _json

            tool_calls.append(
                ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=_json.loads(tc["function"].get("arguments", "{}")),
                )
            )
        usage_data = data.get("usage", {})
        return CompletionResponse(
            content=msg.get("content"),
            tool_calls=tool_calls,
            usage=Usage(
                prompt_tokens=usage_data.get("prompt_tokens", 0),
                completion_tokens=usage_data.get("completion_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0),
            ),
            model=data.get("model", request.model or ""),
            provider=self.name,
            finish_reason=choice.get("finish_reason"),
            raw=data,
        )

    async def stream(self, request: CompletionRequest) -> Any:
        # simplified: fall back to complete
        resp = await self.complete(request)
        if resp.content:
            yield resp.content

    async def health_check(self) -> bool:
        return bool(self.api_key)


class AnthropicProvider(BaseProvider):
    name = "anthropic"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = "https://api.anthropic.com/v1",
        timeout: float = 60.0,
    ) -> None:
        super().__init__(api_key=api_key, base_url=base_url, timeout=timeout)

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        if not self.api_key:
            raise RuntimeError("Anthropic API key not configured")
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        # separate system
        system = None
        messages = []
        for m in request.messages:
            if m.role.value == "system":
                system = m.content
            else:
                messages.append({"role": m.role.value, "content": m.content})
        payload: dict[str, Any] = {
            "model": request.model or "claude-3-5-sonnet-20241022",
            "max_tokens": request.max_tokens or 1024,
            "messages": messages,
            "temperature": request.temperature,
        }
        if system:
            payload["system"] = system
        async with httpx.AsyncClient(timeout=request.timeout or self.timeout) as client:
            resp = await client.post(f"{self.base_url}/messages", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        content_blocks = data.get("content", [])
        text = "".join(b.get("text", "") for b in content_blocks if b.get("type") == "text")
        usage_data = data.get("usage", {})
        return CompletionResponse(
            content=text,
            usage=Usage(
                prompt_tokens=usage_data.get("input_tokens", 0),
                completion_tokens=usage_data.get("output_tokens", 0),
                total_tokens=usage_data.get("input_tokens", 0) + usage_data.get("output_tokens", 0),
            ),
            model=data.get("model", request.model or ""),
            provider=self.name,
            finish_reason=data.get("stop_reason"),
            raw=data,
        )

    async def health_check(self) -> bool:
        return bool(self.api_key)


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout: float = 60.0,
    ) -> None:
        super().__init__(api_key=api_key, base_url=base_url, timeout=timeout)

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        if not self.api_key:
            raise RuntimeError("Gemini API key not configured")
        model = request.model or "gemini-1.5-flash"
        contents = []
        for m in request.messages:
            role = "user" if m.role.value in {"user", "system"} else "model"
            contents.append({"role": role, "parts": [{"text": m.content or ""}]})
        payload = {"contents": contents, "generationConfig": {"temperature": request.temperature}}
        if request.max_tokens:
            gen_config = payload["generationConfig"]
            if isinstance(gen_config, dict):
                gen_config["maxOutputTokens"] = request.max_tokens
        url = f"{self.base_url}/models/{model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=request.timeout or self.timeout) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        candidates = data.get("candidates", [])
        text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
        usage_data = data.get("usageMetadata", {})
        return CompletionResponse(
            content=text,
            usage=Usage(
                prompt_tokens=usage_data.get("promptTokenCount", 0),
                completion_tokens=usage_data.get("candidatesTokenCount", 0),
                total_tokens=usage_data.get("totalTokenCount", 0),
            ),
            model=model,
            provider=self.name,
            raw=data,
        )

    async def health_check(self) -> bool:
        return bool(self.api_key)


class OllamaProvider(BaseProvider):
    name = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434", timeout: float = 120.0) -> None:
        super().__init__(api_key=None, base_url=base_url, timeout=timeout)

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        payload = {
            "model": request.model or "llama3.1",
            "messages": [{"role": m.role.value, "content": m.content} for m in request.messages],
            "stream": False,
            "options": {"temperature": request.temperature},
        }
        async with httpx.AsyncClient(timeout=request.timeout or self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        msg = data.get("message", {})
        return CompletionResponse(
            content=msg.get("content"),
            usage=Usage(
                prompt_tokens=data.get("prompt_eval_count", 0),
                completion_tokens=data.get("eval_count", 0),
                total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
            ),
            model=data.get("model", request.model or ""),
            provider=self.name,
            raw=data,
        )

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False
