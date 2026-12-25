"""Tests for repair engine."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("packages/repair")))
sys.path.insert(0, str(Path("packages/llm")))

from repomind_llm import LLMGateway, ModelRegistry, ModelSpec, ProviderRegistry
from repomind_llm.types import CompletionRequest, CompletionResponse, Usage
from repomind_repair import RepairEngine


class FakeProvider:
    name = "fake"

    def __init__(self, payloads: list[dict]) -> None:
        self.payloads = payloads
        self.i = 0

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        data = self.payloads[self.i] if self.i < len(self.payloads) else self.payloads[-1]
        self.i += 1
        return CompletionResponse(
            content=json.dumps(data), model="fake", provider="fake", usage=Usage(total_tokens=10)
        )

    async def health_check(self) -> bool:
        return True


def _gateway(payloads: list[dict]) -> LLMGateway:
    providers = ProviderRegistry()
    providers.register("fake", FakeProvider(payloads))
    models = ModelRegistry()
    models.register(
        ModelSpec(
            id="fake", provider="fake", display_name="Fake", tasks=["code_generation", "planning"]
        )
    )
    return LLMGateway(providers, models)


def test_plan_and_patch() -> None:
    payloads = [
        {
            "summary": "fix",
            "steps": [],
            "affected_files": ["a.py"],
            "tests_to_run": ["t.py"],
            "regression_tests": ["t2.py"],
        },
        {"new_content": "def foo():\n    return 2\n", "explanation": "change return"},
    ]
    gw = _gateway(payloads)
    engine = RepairEngine(gw, authorized_roots=[tempfile.gettempdir()])
    plan = asyncio.run(
        engine.plan_repair([], {"a.py": "def foo():\n    return 1\n"}, requirements="fix")
    )
    assert plan.summary == "fix"
    patch = asyncio.run(engine.generate_patch("a.py", "def foo():\n    return 1\n", plan))
    assert patch.explanation == "change return"
    assert "---" in patch.diff


def test_validation_unauthorized() -> None:
    payloads = [{"new_content": "x", "explanation": "e"}]
    gw = _gateway(payloads)
    engine = RepairEngine(gw, authorized_roots=[tempfile.gettempdir()])
    patch = asyncio.run(engine.generate_patch("secret.py", "old", None))
    vr = engine.validate_patch(patch, workspace_root="/etc")
    assert vr.valid is False
    assert any("authorized" in e for e in vr.errors)


def test_validation_syntax() -> None:
    payloads = [{"new_content": "def foo(\n", "explanation": "e"}]
    gw = _gateway(payloads)
    engine = RepairEngine(gw, authorized_roots=[tempfile.gettempdir()])
    patch = asyncio.run(engine.generate_patch("a.py", "def foo():\n    pass\n", None))
    vr = engine.validate_patch(patch, workspace_root=tempfile.gettempdir())
    assert vr.valid is False
    assert any("Syntax" in e for e in vr.errors)


def test_apply_requires_approval() -> None:
    payloads = [{"new_content": "new", "explanation": "e"}]
    gw = _gateway(payloads)
    engine = RepairEngine(gw, authorized_roots=[tempfile.gettempdir()])
    patch = asyncio.run(engine.generate_patch("a.py", "old", None))
    try:
        engine.apply_patch(patch, workspace_root=tempfile.gettempdir(), approved=False)
        raise AssertionError("should raise")
    except PermissionError:
        pass


def test_apply_and_rollback() -> None:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "a.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write("old")
        payloads = [{"new_content": "new", "explanation": "e"}]
        gw = _gateway(payloads)
        engine = RepairEngine(gw, authorized_roots=[d])
        patch = asyncio.run(engine.generate_patch("a.py", "old", None))
        # set original_hash to current file hash
        patch.original_hash = hashlib.sha256(b"old").hexdigest()
        record = engine.apply_patch(patch, workspace_root=d, approved=True)
        assert record.action == "apply"
        with open(path, encoding="utf-8") as f:
            assert f.read() == "new"
        # rollback
        rb = engine.rollback(patch.id, workspace_root=d)
        assert rb.action == "rollback"
        with open(path, encoding="utf-8") as f:
            assert f.read() == "old"


def test_conflict_detection() -> None:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "a.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write("changed by user")
        payloads = [{"new_content": "new", "explanation": "e"}]
        gw = _gateway(payloads)
        engine = RepairEngine(gw, authorized_roots=[d])
        patch = asyncio.run(engine.generate_patch("a.py", "old", None))
        patch.original_hash = hashlib.sha256(b"old").hexdigest()
        try:
            engine.apply_patch(patch, workspace_root=d, approved=True)
            raise AssertionError("should raise conflict")
        except ValueError as exc:
            assert "Conflict" in str(exc)


def test_reject_and_preview() -> None:
    payloads = [{"new_content": "new", "explanation": "e"}]
    gw = _gateway(payloads)
    engine = RepairEngine(gw, authorized_roots=[tempfile.gettempdir()])
    patch = asyncio.run(engine.generate_patch("a.py", "old", None))
    assert engine.preview(patch) == patch.diff
    engine.reject(patch.id)
    assert patch.status == "rejected"
