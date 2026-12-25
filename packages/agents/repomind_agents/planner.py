"""Planner agent."""

from __future__ import annotations

import json
from typing import Any

from repomind_llm import CompletionRequest, LLMGateway, Message, Role, ToolDefinition

from .schemas import PlannerResult

PLANNER_PROMPT = """You are the RepoMind Planner agent.

Understand the developer request. Identify the actual objective. Determine missing information.
Break complex tasks into subtasks. Identify relevant repository areas. Select tools.
Define completion criteria. Create an investigation plan.

Rules:
- Cite exact file paths when known.
- Include line numbers when available.
- Distinguish facts from hypotheses.
- Report uncertainty.
- Never invent source references.
- Do not modify code.
- Return ONLY a JSON object matching this schema:
{
  "objective": string,
  "missing_information": [string],
  "subtasks": [{"id": string, "title": string, "description": string}],
  "relevant_areas": [string],
  "selected_tools": [string],
  "completion_criteria": [string],
  "investigation_plan": [string]
}
"""


class PlannerAgent:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    def _tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                name="search_code",
                description="Search code by keyword",
                parameters={"type": "object", "properties": {"query": {"type": "string"}}},
            ),
            ToolDefinition(
                name="read_file",
                description="Read a file by path",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
            ),
            ToolDefinition(
                name="list_symbols",
                description="List symbols in a file",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
            ),
        ]

    async def run(
        self, request: str, repository_context: dict[str, Any] | None = None
    ) -> PlannerResult:
        ctx = repository_context or {}
        user_msg = f"Request: {request}\nRepository context: {json.dumps(ctx)}"
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=PLANNER_PROMPT),
                Message(role=Role.USER, content=user_msg),
            ],
            task="planning",
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        resp = await self.gateway.complete(req)
        content = resp.content or "{}"
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            # try to extract json
            start = content.find("{")
            end = content.rfind("}")
            data = json.loads(content[start : end + 1]) if start >= 0 else {}
        return PlannerResult.from_dict(data)
