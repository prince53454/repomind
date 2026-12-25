"""Code reviewer agent."""

from __future__ import annotations

import json
from typing import Any

from repomind_llm import CompletionRequest, LLMGateway, Message, Role

from .schemas import ReviewReport

REVIEW_PROMPT = """You are the RepoMind Code Reviewer.

Evaluate the provided code for:
- Correctness.
- Maintainability.
- Readability.
- Performance.
- Duplication.
- Complexity.
- Error handling.
- Architectural consistency.
- Test adequacy.

Rules:
- Cite exact file paths and line numbers.
- Every finding includes severity, evidence, file, line, explanation, remediation, confidence.
- Do not claim unverified issues.
- Return ONLY JSON:
{
  "summary": string,
  "score": number,
  "categories": {"correctness": number},
  "findings": [{"id": string, "title": string,
    "severity": "info"|"low"|"medium"|"high"|"critical",
    "evidence": string, "file_path": string, "line": number|null,
    "explanation": string, "remediation": string,
    "confidence": number, "confirmed": boolean, "category": string}]
}
"""


class CodeReviewerAgent:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    async def review(
        self, code_files: dict[str, str], context: dict[str, Any] | None = None
    ) -> ReviewReport:
        user_msg = f"Code files: {json.dumps(code_files)}\nContext: {json.dumps(context or {})}"
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=REVIEW_PROMPT),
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
        return ReviewReport.from_dict(data)
