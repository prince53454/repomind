"""Code analyst agent."""

from __future__ import annotations

import json
from typing import Any

from repomind_llm import CompletionRequest, LLMGateway, Message, Role, ToolDefinition

from .schemas import CodeAnalystResult

ANALYST_PROMPT = """You are the RepoMind Code Analyst agent.

Analyze retrieved source code. Understand functions and classes. Trace imports and calls.
Identify relevant dependencies. Examine execution paths. Connect code to tests.
Identify potential failure locations. Produce evidence-backed findings.

Rules:
- Cite exact file paths.
- Include line numbers when available.
- Distinguish facts from hypotheses (use kind: "fact" or "hypothesis").
- Report uncertainty.
- Avoid invented source references; only cite evidence provided.
- Do not modify code.
- Return ONLY a JSON object matching this schema:
{
  "summary": string,
  "findings": [{"title": string, "description": string, "kind": "fact"|"hypothesis",
    "confidence": number, "uncertainty": string, "evidence": [
      {"file_path": string, "start_line": number|null,
        "end_line": number|null, "snippet": string|null}
    ]}],
  "failure_locations": [{"file_path": string, "line": number|null, "reason": string}],
  "dependencies": [string],
  "test_connections": [string]
}
"""


class CodeAnalystAgent:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    def _tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                name="read_file",
                description="Read a file by path",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
            ),
            ToolDefinition(
                name="get_symbols",
                description="Get symbols for a file",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
            ),
            ToolDefinition(
                name="get_dependencies",
                description="Get dependencies for a file",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
            ),
        ]

    async def run(
        self, evidence: list[dict[str, Any]], request: str | None = None
    ) -> CodeAnalystResult:
        user_msg = f"Request: {request or ''}\nEvidence: {json.dumps(evidence)}"
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=ANALYST_PROMPT),
                Message(role=Role.USER, content=user_msg),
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
        return CodeAnalystResult.from_dict(data)
