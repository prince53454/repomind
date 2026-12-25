"""Autonomous debugging system."""

from __future__ import annotations

import json
from typing import Any

from repomind_llm import CompletionRequest, LLMGateway, Message, Role

from .schemas import DebugReport

DEBUG_PROMPT = """You are the RepoMind Autonomous Debugger.

Investigate the problem across multiple files. Do not inspect only the file named by the developer.

Follow these steps:
1. Parse the problem.
2. Identify the expected behavior.
3. Identify actual behavior.
4. Inspect stack traces and logs.
5. Search relevant source code.
6. Trace dependencies.
7. Examine related tests.
8. Generate root cause hypotheses.
9. Rank hypotheses by evidence.
10. Investigate competing hypotheses.
11. Identify the most likely root cause.
12. Provide supporting evidence.
13. Recommend a minimal repair.

Rules:
- Cite exact file paths.
- Include line numbers when available.
- Distinguish facts from hypotheses. Do not present a hypothesis as a proven fact.
- Report uncertainty.
- Avoid invented source references.
- Do not modify code.
- Return ONLY a JSON object matching this schema:
{
  "problem_summary": string,
  "expected_behavior": string,
  "actual_behavior": string,
  "root_cause": string,
  "root_cause_is_hypothesis": true,
  "affected_files": [{"path": string, "lines": string, "role": string}],
  "evidence": [{"source": string, "content": string, "supports": string}],
  "confidence": number,
  "uncertainty": string,
  "alternative_explanations": [string],
  "recommended_fix": {"description": string, "minimal_changes": [string], "tests_to_run": [string]},
  "hypotheses": [{"id": string, "description": string,
    "evidence_for": [string], "evidence_against": [string], "score": number}]
}
"""


class AutonomousDebugger:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    async def investigate(
        self,
        problem: str,
        stack_trace: str | None = None,
        logs: str | None = None,
        evidence: list[dict[str, Any]] | None = None,
        repository_context: dict[str, Any] | None = None,
    ) -> DebugReport:
        evidence = evidence or []
        user_msg = (
            f"Problem: {problem}\n"
            f"Stack trace: {stack_trace or ''}\n"
            f"Logs: {logs or ''}\n"
            f"Evidence: {json.dumps(evidence)}\n"
            f"Repository context: {json.dumps(repository_context or {})}"
        )
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=DEBUG_PROMPT),
                Message(role=Role.USER, content=user_msg),
            ],
            task="debugging",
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
        report = DebugReport.from_dict(data)
        # enforce hypothesis flag
        report.root_cause_is_hypothesis = True
        return report
