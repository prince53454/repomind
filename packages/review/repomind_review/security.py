"""Security analyst agent."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from repomind_llm import CompletionRequest, LLMGateway, Message, Role

from .schemas import SecurityReport

SECURITY_PROMPT = """You are the RepoMind Security Analyst.

Evaluate the provided code for:
- Injection risks.
- Authentication weaknesses.
- Authorization problems.
- Secret exposure.
- Unsafe deserialization.
- Insecure dependencies.
- Path traversal.
- Command execution risks.
- Insecure configurations.
- Common vulnerability patterns.

Rules:
- Every finding includes severity, evidence, file and line reference,
  explanation, suggested remediation, confidence.
- Avoid reporting speculative vulnerabilities as confirmed (set confirmed=false when uncertain).
- Use established scanner results if provided.
- Return ONLY JSON:
{
  "summary": string,
  "scanner_results": {},
  "findings": [{"id": string, "title": string,
    "severity": "info"|"low"|"medium"|"high"|"critical",
    "evidence": string, "file_path": string, "line": number|null,
    "explanation": string, "remediation": string,
    "confidence": number, "confirmed": boolean, "category": string}]
}
"""


class SecurityAnalystAgent:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    def run_semgrep(self, repo_root: str) -> dict[str, Any]:
        if not shutil.which("semgrep"):
            return {"available": False}
        try:
            proc = subprocess.run(
                ["semgrep", "--json", "--quiet", repo_root],
                capture_output=True,
                text=True,
                timeout=300,
            )
            try:
                return {"available": True, "data": json.loads(proc.stdout or "{}")}
            except json.JSONDecodeError:
                return {"available": True, "raw": proc.stdout[:4000]}
        except Exception as exc:
            return {"available": True, "error": str(exc)}

    def run_dependency_check(self, repo_root: str) -> dict[str, Any]:
        # pip-audit if available
        if not shutil.which("pip-audit"):
            return {"available": False}
        try:
            proc = subprocess.run(
                ["pip-audit", "--format", "json"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                timeout=300,
            )
            try:
                return {"available": True, "data": json.loads(proc.stdout or "{}")}
            except json.JSONDecodeError:
                return {"available": True, "raw": proc.stdout[:4000]}
        except Exception as exc:
            return {"available": True, "error": str(exc)}

    async def analyze(
        self,
        code_files: dict[str, str],
        repo_root: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> SecurityReport:
        scanner_results: dict[str, Any] = {}
        if repo_root:
            scanner_results["semgrep"] = self.run_semgrep(repo_root)
            scanner_results["pip_audit"] = self.run_dependency_check(repo_root)

        user_msg = (
            f"Code files: {json.dumps(code_files)}\n"
            f"Scanner results: {json.dumps(scanner_results)}\n"
            f"Context: {json.dumps(context or {})}"
        )
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=SECURITY_PROMPT),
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
        data["scanner_results"] = scanner_results
        return SecurityReport.from_dict(data)
