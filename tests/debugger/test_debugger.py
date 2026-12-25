"""Tests for autonomous debugger."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path("packages/debugger")))
sys.path.insert(0, str(Path("packages/llm")))

from repomind_debugger import AutonomousDebugger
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
            usage=Usage(total_tokens=20),
        )

    async def health_check(self) -> bool:
        return True


def _gateway(payload: dict) -> LLMGateway:
    providers = ProviderRegistry()
    providers.register("fake", FakeProvider(payload))
    models = ModelRegistry()
    models.register(ModelSpec(id="fake", provider="fake", display_name="Fake", tasks=["debugging"]))
    return LLMGateway(providers, models)


def test_debug_auth_failure() -> None:
    payload = {
        "problem_summary": "Auth failure",
        "expected_behavior": "Login succeeds",
        "actual_behavior": "401 returned",
        "root_cause": "Token validation uses wrong secret",
        "root_cause_is_hypothesis": True,
        "affected_files": [{"path": "auth/token.py", "lines": "10-20", "role": "validation"}],
        "evidence": [
            {
                "source": "auth/token.py:12",
                "content": "secret = os.getenv('WRONG')",
                "supports": "wrong secret",
            }
        ],
        "confidence": 0.7,
        "uncertainty": "Could be env misconfig",
        "alternative_explanations": ["Expired token", "Clock skew"],
        "recommended_fix": {
            "description": "Use correct secret",
            "minimal_changes": ["auth/token.py:12"],
            "tests_to_run": ["tests/test_auth.py"],
        },
        "hypotheses": [
            {
                "id": "h1",
                "description": "Wrong secret",
                "evidence_for": ["line 12"],
                "evidence_against": [],
                "score": 0.7,
            }
        ],
    }
    gw = _gateway(payload)
    dbg = AutonomousDebugger(gw)
    report = asyncio.run(
        dbg.investigate(
            "authentication failure",
            stack_trace="Traceback...",
            logs="401",
            evidence=[{"file": "auth/token.py"}],
        )
    )
    assert report.root_cause_is_hypothesis is True
    assert report.confidence == 0.7
    assert report.affected_files[0].path == "auth/token.py"
    assert len(report.hypotheses) == 1
    assert "Expired token" in report.alternative_explanations


def test_hypothesis_not_fact() -> None:
    payload = {
        "problem_summary": "p",
        "expected_behavior": "e",
        "actual_behavior": "a",
        "root_cause": "maybe x",
        "root_cause_is_hypothesis": False,
        "affected_files": [],
        "evidence": [],
        "confidence": 0.3,
        "uncertainty": "low evidence",
        "alternative_explanations": [],
        "recommended_fix": {
            "description": "investigate",
            "minimal_changes": [],
            "tests_to_run": [],
        },
        "hypotheses": [],
    }
    gw = _gateway(payload)
    dbg = AutonomousDebugger(gw)
    report = asyncio.run(dbg.investigate("broken import"))
    # enforce hypothesis flag even if model claims fact
    assert report.root_cause_is_hypothesis is True
