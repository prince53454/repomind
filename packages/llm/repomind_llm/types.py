"""LLM integration types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class Message:
    role: Role
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None


@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class CompletionRequest:
    messages: list[Message]
    model: str | None = None
    task: str | None = None
    temperature: float = 0.2
    max_tokens: int | None = None
    tools: list[ToolDefinition] = field(default_factory=list)
    tool_choice: str | None = None
    response_format: dict[str, Any] | None = None
    stream: bool = False
    timeout: float = 60.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CompletionResponse:
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""
    provider: str = ""
    finish_reason: str | None = None
    raw: Any = None


@dataclass
class ModelCapabilities:
    streaming: bool = True
    tool_calling: bool = False
    structured_output: bool = False
    vision: bool = False
    embeddings: bool = False
    max_context_tokens: int = 8192


@dataclass
class ModelSpec:
    id: str
    provider: str
    display_name: str
    capabilities: ModelCapabilities = field(default_factory=ModelCapabilities)
    cost_per_1k_prompt: float = 0.0
    cost_per_1k_completion: float = 0.0
    tasks: list[str] = field(default_factory=list)
