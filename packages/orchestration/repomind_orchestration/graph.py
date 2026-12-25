"""LangGraph-based multi-agent orchestration."""

from __future__ import annotations

import contextlib
import time
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .state import AgentState


def _check_limits(state: AgentState) -> str | None:
    if state.get("cancelled"):
        return "cancelled"
    iters = state.get("iteration_count", 0)
    if iters >= state.get("max_iterations", 10):
        return "max_iterations"
    tokens = state.get("token_count", 0)
    if tokens >= state.get("max_tokens", 100000):
        return "max_tokens"
    start = state.get("start_time", time.time())
    if time.time() - start >= state.get("max_time_seconds", 300):
        return "max_time"
    tools = state.get("tool_call_count", 0)
    if tools >= state.get("max_tool_calls", 50):
        return "max_tool_calls"
    return None


def plan_node(state: AgentState) -> dict[str, Any]:
    limit = _check_limits(state)
    if limit:
        return {"stage": "failed", "error": f"Execution limit reached: {limit}"}
    plan = state.get("investigation_plan", [])
    if not plan:
        plan = ["Understand request", "Retrieve evidence", "Analyze", "Propose findings"]
    return {
        "investigation_plan": plan,
        "stage": "planned",
        "iteration_count": state.get("iteration_count", 0) + 1,
        "execution_trace": [{"node": "plan", "stage": "planned", "ts": time.time()}],
    }


def retrieve_node(state: AgentState) -> dict[str, Any]:
    limit = _check_limits(state)
    if limit:
        return {"stage": "failed", "error": f"Execution limit reached: {limit}"}
    evidence = state.get("retrieved_evidence", [])
    # placeholder: real retrieval via context engine
    if not evidence:
        evidence = [{"kind": "code", "content": "placeholder evidence", "score": 0.5}]
    return {
        "retrieved_evidence": evidence,
        "stage": "retrieved",
        "iteration_count": state.get("iteration_count", 0) + 1,
        "execution_trace": [{"node": "retrieve", "stage": "retrieved", "ts": time.time()}],
    }


def analyze_node(state: AgentState) -> dict[str, Any]:
    limit = _check_limits(state)
    if limit:
        return {"stage": "failed", "error": f"Execution limit reached: {limit}"}
    findings = state.get("proposed_findings", [])
    if not findings:
        findings = [{"title": "Initial analysis", "confidence": 0.5}]
    return {
        "proposed_findings": findings,
        "stage": "analyzed",
        "iteration_count": state.get("iteration_count", 0) + 1,
        "execution_trace": [{"node": "analyze", "stage": "analyzed", "ts": time.time()}],
    }


def patch_node(state: AgentState) -> dict[str, Any]:
    limit = _check_limits(state)
    if limit:
        return {"stage": "failed", "error": f"Execution limit reached: {limit}"}
    patches = state.get("generated_patches", [])
    # only generate if findings exist
    if state.get("proposed_findings") and not patches:
        patches = [{"file": "example.py", "diff": "# patch", "status": "proposed"}]
    return {
        "generated_patches": patches,
        "stage": "patched",
        "iteration_count": state.get("iteration_count", 0) + 1,
        "execution_trace": [{"node": "patch", "stage": "patched", "ts": time.time()}],
    }


def test_node(state: AgentState) -> dict[str, Any]:
    limit = _check_limits(state)
    if limit:
        return {"stage": "failed", "error": f"Execution limit reached: {limit}"}
    results = state.get("test_results", [])
    if state.get("generated_patches") and not results:
        results = [{"status": "passed", "count": 1}]
    return {
        "test_results": results,
        "stage": "tested",
        "iteration_count": state.get("iteration_count", 0) + 1,
        "execution_trace": [{"node": "test", "stage": "tested", "ts": time.time()}],
    }


def approval_node(state: AgentState) -> dict[str, Any]:
    # interrupt for human approval
    decision = interrupt({"type": "approval", "patches": state.get("generated_patches", [])})
    approved = bool(decision.get("approved")) if isinstance(decision, dict) else False
    return {
        "approval_state": "approved" if approved else "rejected",
        "stage": "approval_decided",
        "execution_trace": [{"node": "approve", "stage": "approval_decided", "ts": time.time()}],
    }


def fail_node(state: AgentState) -> dict[str, Any]:
    return {
        "final_report": f"Failed: {state.get('error')}",
        "stage": "failed",
        "execution_trace": [{"node": "fail", "stage": "failed", "ts": time.time()}],
    }


def report_node(state: AgentState) -> dict[str, Any]:
    report = f"Request: {state.get('request')}\nStage: {state.get('stage')}\nFindings: {len(state.get('proposed_findings', []))}"  # noqa: E501
    return {
        "final_report": report,
        "stage": "completed",
        "execution_trace": [{"node": "report", "stage": "completed", "ts": time.time()}],
    }


def route_after_test(state: AgentState) -> str:
    if state.get("cancelled"):
        return "report"
    if state.get("generated_patches"):
        return "approve"
    return "report"


def route_after_approval(state: AgentState) -> str:
    if state.get("approval_state") == "approved":
        return "report"
    return "report"


def build_graph() -> Any:
    builder = StateGraph(AgentState)
    builder.add_node("plan", plan_node)
    builder.add_node("retrieve", retrieve_node)
    builder.add_node("analyze", analyze_node)
    builder.add_node("patch", patch_node)
    builder.add_node("test", test_node)
    builder.add_node("approve", approval_node)
    builder.add_node("report", report_node)
    builder.add_node("fail", fail_node)

    def fail_route(state: AgentState) -> str:
        if state.get("stage") == "failed":
            return "fail"
        return "ok"

    builder.add_edge(START, "plan")
    builder.add_conditional_edges("plan", fail_route, {"fail": "fail", "ok": "retrieve"})
    builder.add_conditional_edges("retrieve", fail_route, {"fail": "fail", "ok": "analyze"})
    builder.add_conditional_edges("analyze", fail_route, {"fail": "fail", "ok": "patch"})
    builder.add_conditional_edges("patch", fail_route, {"fail": "fail", "ok": "test"})

    def test_route(state: AgentState) -> str:
        if state.get("stage") == "failed":
            return "fail"
        if state.get("generated_patches"):
            return "approve"
        return "report"

    builder.add_conditional_edges(
        "test", test_route, {"fail": "fail", "approve": "approve", "report": "report"}
    )
    builder.add_conditional_edges("approve", route_after_approval, {"report": "report"})
    builder.add_edge("report", END)
    builder.add_edge("fail", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)


class OrchestrationEngine:
    def __init__(self) -> None:
        self.graph = build_graph()

    def run(self, initial_state: dict[str, Any], thread_id: str = "default") -> dict[str, Any]:
        config = {"configurable": {"thread_id": thread_id}}
        result = self.graph.invoke(initial_state, config=config)
        return result if isinstance(result, dict) else {}

    def resume(self, thread_id: str, decision: dict[str, Any]) -> dict[str, Any]:
        from langgraph.types import Command

        config = {"configurable": {"thread_id": thread_id}}
        result = self.graph.invoke(Command(resume=decision), config=config)
        return result if isinstance(result, dict) else {}

    def cancel(self, thread_id: str) -> None:
        config = {"configurable": {"thread_id": thread_id}}
        with contextlib.suppress(Exception):
            self.graph.update_state(config, {"cancelled": True})
