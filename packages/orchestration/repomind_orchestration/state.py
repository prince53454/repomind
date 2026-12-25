"""Typed agent state for orchestration."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    request: str
    repository_id: str | None
    commit_sha: str | None
    repository_context: dict[str, Any]
    investigation_plan: list[str]
    retrieved_evidence: list[dict[str, Any]]
    messages: Annotated[list[Any], add_messages]
    execution_trace: Annotated[list[dict[str, Any]], operator.add]
    tool_results: list[dict[str, Any]]
    stage: str
    proposed_findings: list[dict[str, Any]]
    generated_patches: list[dict[str, Any]]
    test_results: list[dict[str, Any]]
    approval_state: str
    final_report: str
    iteration_count: int
    token_count: int
    tool_call_count: int
    start_time: float
    cancelled: bool
    error: str | None
    # limits
    max_iterations: int
    max_tokens: int
    max_time_seconds: float
    max_tool_calls: int
