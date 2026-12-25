"""Tests for specialized agents."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path("packages/agents")))
sys.path.insert(0, str(Path("packages/llm")))

from repomind_agents import CodeAnalystAgent, PlannerAgent
from repomind_llm import LLMGateway, ModelRegistry, ModelSpec, ProviderRegistry
from repomind_llm.types import CompletionRequest, CompletionResponse, Usage


class FakeProvider:
    name = "fake"

    def __init__(self, payload: dict) -> None:
        self.payload = payload

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        return CompletionResponse(
            content=json.dumps(self.payload),
            model="fake",
            provider="fake",
            usage=Usage(total_tokens=10),
        )

    async def health_check(self) -> bool:
        return True


def _gateway(payload: dict) -> LLMGateway:
    providers = ProviderRegistry()
    providers.register("fake", FakeProvider(payload))
    models = ModelRegistry()
    models.register(
        ModelSpec(
            id="fake", provider="fake", display_name="Fake", tasks=["planning", "code_analysis"]
        )
    )
    return LLMGateway(providers, models)


def test_planner() -> None:
    payload = {
        "objective": "Fix login bug",
        "missing_information": ["Which module"],
        "subtasks": [{"id": "1", "title": "Find code", "description": "Search"}],
        "relevant_areas": ["src/auth.py"],
        "selected_tools": ["search_code"],
        "completion_criteria": ["Tests pass"],
        "investigation_plan": ["Search", "Analyze"],
    }
    gw = _gateway(payload)
    agent = PlannerAgent(gw)
    result = asyncio.run(agent.run("fix login"))
    assert result.objective == "Fix login bug"
    assert len(result.subtasks) == 1
    assert "src/auth.py" in result.relevant_areas


def test_analyst() -> None:
    payload = {
        "summary": "Found issue",
        "findings": [
            {
                "title": "Null check missing",
                "description": "Function foo lacks null check",
                "kind": "fact",
                "confidence": 0.9,
                "uncertainty": "",
                "evidence": [
                    {
                        "file_path": "src/auth.py",
                        "start_line": 10,
                        "end_line": 12,
                        "snippet": "def foo",
                    }
                ],
            }
        ],
        "failure_locations": [{"file_path": "src/auth.py", "line": 11, "reason": "null deref"}],
        "dependencies": ["os"],
        "test_connections": ["test_auth.py"],
    }
    gw = _gateway(payload)
    agent = CodeAnalystAgent(gw)
    result = asyncio.run(agent.run([{"file": "src/auth.py"}], request="fix login"))
    assert result.findings[0].kind == "fact"
    assert result.findings[0].evidence[0].file_path == "src/auth.py"
    assert result.findings[0].evidence[0].start_line == 10
    assert len(result.failure_locations) == 1
