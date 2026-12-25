"""Autonomous code repair engine."""

from __future__ import annotations

import ast
import difflib
import hashlib
import json
import os
import time
from typing import Any

from repomind_llm import CompletionRequest, LLMGateway, Message, Role

from .schemas import ChangeRecord, Patch, RepairPlan, ValidationResult

REPAIR_PLAN_PROMPT = """You are the RepoMind Repair Planner.

Given findings, source code, repository context, tests,
and repair requirements, create a minimal repair plan.

Rules:
- Prefer minimal changes.
- Do not overwrite user changes.
- Explain why each modification is necessary.
- Generate regression tests.
- Identify test impact.
- Return ONLY JSON:
{
  "summary": string,
  "steps": [{"order": number, "description": string, "file_path": string, "rationale": string}],
  "affected_files": [string],
  "tests_to_run": [string],
  "regression_tests": [string]
}
"""

PATCH_PROMPT = """You are the RepoMind Patch Generator.

Generate the new full content for the target file after applying the minimal repair.
Do not include markdown. Return ONLY JSON:
{"new_content": string, "explanation": string}
"""


class RepairEngine:
    def __init__(self, gateway: LLMGateway, authorized_roots: list[str] | None = None) -> None:
        self.gateway = gateway
        self.authorized_roots = [os.path.abspath(r) for r in (authorized_roots or ["."])]
        self._backups: dict[str, str] = {}
        self._change_log: list[ChangeRecord] = []
        self._patches: dict[str, Patch] = {}

    def _hash(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()

    def _is_authorized(self, file_path: str, workspace_root: str) -> bool:
        root = os.path.abspath(workspace_root)
        if root not in self.authorized_roots and not any(
            root.startswith(r) for r in self.authorized_roots
        ):
            # allow if root under an authorized root
            pass
        target = os.path.abspath(
            file_path if os.path.isabs(file_path) else os.path.join(root, file_path)
        )
        for r in self.authorized_roots:
            try:
                if os.path.commonpath([r, target]) == r:
                    return True
            except ValueError:
                continue
        return False

    async def plan_repair(
        self,
        findings: list[dict[str, Any]],
        source_files: dict[str, str],
        context: dict[str, Any] | None = None,
        tests: list[str] | None = None,
        requirements: str = "",
    ) -> RepairPlan:
        user_msg = (
            f"Findings: {json.dumps(findings)}\n"
            f"Source files: {json.dumps(source_files)}\n"
            f"Context: {json.dumps(context or {})}\n"
            f"Tests: {json.dumps(tests or [])}\n"
            f"Requirements: {requirements}"
        )
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=REPAIR_PLAN_PROMPT),
                Message(role=Role.USER, content=user_msg),
            ],
            task="code_generation",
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
        return RepairPlan.from_dict(data)

    async def generate_patch(
        self,
        file_path: str,
        original_content: str,
        plan: RepairPlan | None = None,
        requirements: str = "",
    ) -> Patch:
        user_msg = (
            f"File: {file_path}\n"
            f"Original content:\n{original_content}\n"
            f"Plan: {plan.to_json() if plan else ''}\n"
            f"Requirements: {requirements}"
        )
        req = CompletionRequest(
            messages=[
                Message(role=Role.SYSTEM, content=PATCH_PROMPT),
                Message(role=Role.USER, content=user_msg),
            ],
            task="code_generation",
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
        new_content = data.get("new_content", original_content)
        explanation = data.get("explanation", "")
        diff = "".join(
            difflib.unified_diff(
                original_content.splitlines(keepends=True),
                new_content.splitlines(keepends=True),
                fromfile=f"a/{file_path}",
                tofile=f"b/{file_path}",
            )
        )
        patch = Patch(
            id=f"patch-{len(self._patches) + 1}",
            file_path=file_path,
            original_content=original_content,
            new_content=new_content,
            diff=diff,
            explanation=explanation,
            original_hash=self._hash(original_content),
        )
        self._patches[patch.id] = patch
        return patch

    def validate_patch(self, patch: Patch, workspace_root: str = ".") -> ValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        # authorized workspace
        if not self._is_authorized(patch.file_path, workspace_root):
            errors.append("File path not in authorized workspace")
        # malformed diff check
        if (
            patch.diff
            and not patch.diff.startswith("---")
            and patch.original_content != patch.new_content
        ):
            errors.append("Malformed patch: missing diff header")
        # syntax validation for python
        if patch.file_path.endswith(".py"):
            try:
                ast.parse(patch.new_content)
            except SyntaxError as exc:
                errors.append(f"Syntax error: {exc}")
        # type checking (best effort, only if mypy available)
        return ValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)

    def preview(self, patch: Patch) -> str:
        return patch.diff

    def reject(self, patch_id: str) -> None:
        patch = self._patches.get(patch_id)
        if patch:
            patch.status = "rejected"

    def apply_patch(
        self,
        patch: Patch,
        workspace_root: str = ".",
        approved: bool = False,
        current_content: str | None = None,
    ) -> ChangeRecord:
        if patch.status == "rejected":
            raise ValueError("Patch rejected")
        if not approved:
            raise PermissionError("User approval required")
        vr = self.validate_patch(patch, workspace_root)
        if not vr.valid:
            raise ValueError(f"Invalid patch: {vr.errors}")
        # conflict detection
        target = (
            patch.file_path
            if os.path.isabs(patch.file_path)
            else os.path.join(workspace_root, patch.file_path)
        )
        target = os.path.abspath(target)
        if current_content is None and os.path.exists(target):
            with open(target, encoding="utf-8") as f:
                current_content = f.read()
        if current_content is not None and self._hash(current_content) != patch.original_hash:
            raise ValueError("Conflict: file modified since patch was generated")
        # preserve original
        original = current_content if current_content is not None else patch.original_content
        self._backups[patch.id] = original
        # write new content
        os.makedirs(os.path.dirname(target), exist_ok=True) if os.path.dirname(target) else None
        with open(target, "w", encoding="utf-8") as f:
            f.write(patch.new_content)
        patch.status = "applied"
        record = ChangeRecord(
            patch_id=patch.id,
            file_path=patch.file_path,
            action="apply",
            timestamp=time.time(),
            backup_path=f"memory:{patch.id}",
        )
        self._change_log.append(record)
        return record

    def rollback(self, patch_id: str, workspace_root: str = ".") -> ChangeRecord:
        patch = self._patches.get(patch_id)
        if patch is None:
            raise KeyError("Unknown patch")
        original = self._backups.get(patch_id, patch.original_content)
        target = (
            patch.file_path
            if os.path.isabs(patch.file_path)
            else os.path.join(workspace_root, patch.file_path)
        )
        target = os.path.abspath(target)
        with open(target, "w", encoding="utf-8") as f:
            f.write(original)
        patch.status = "rolled_back"
        record = ChangeRecord(
            patch_id=patch_id,
            file_path=patch.file_path,
            action="rollback",
            timestamp=time.time(),
        )
        self._change_log.append(record)
        return record

    def change_log(self) -> list[ChangeRecord]:
        return list(self._change_log)
