"""Execution limits and timeouts."""

from __future__ import annotations

import threading
from typing import Any


class ExecutionLimits:
    def __init__(
        self,
        max_iterations: int = 10,
        max_tokens: int = 100000,
        max_time_seconds: float = 300.0,
        max_tool_calls: int = 50,
    ) -> None:
        self.max_iterations = max_iterations
        self.max_tokens = max_tokens
        self.max_time_seconds = max_time_seconds
        self.max_tool_calls = max_tool_calls

    def check(self, state: dict[str, Any]) -> str | None:
        if state.get("cancelled"):
            return "cancelled"
        if state.get("iteration_count", 0) >= self.max_iterations:
            return "max_iterations"
        if state.get("token_count", 0) >= self.max_tokens:
            return "max_tokens"
        import time

        start = state.get("start_time")
        if start is not None and time.time() - start >= self.max_time_seconds:
            return "max_time"
        if state.get("tool_call_count", 0) >= self.max_tool_calls:
            return "max_tool_calls"
        return None


class Timeout:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds

    def run(self, func: Any, *args: Any, **kwargs: Any) -> Any:
        result: dict[str, Any] = {}

        def target() -> None:
            try:
                result["value"] = func(*args, **kwargs)
            except Exception as exc:
                result["error"] = exc

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        thread.join(self.seconds)
        if thread.is_alive():
            raise TimeoutError(f"Timed out after {self.seconds}s")
        if "error" in result:
            raise result["error"]
        return result.get("value")
