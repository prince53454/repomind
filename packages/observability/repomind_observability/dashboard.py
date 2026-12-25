"""Observability dashboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .metrics import MetricsCollector
from .tracer import Tracer


def build_dashboard(
    tracer: Tracer, metrics: MetricsCollector, logger_records: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    spans = tracer.export()
    return {
        "timeline": spans,
        "metrics": metrics.summary(),
        "logs": logger_records or [],
        "health": {
            "span_count": len(spans),
            "error_spans": sum(1 for s in spans if s["status"] == "error"),
        },
    }


def to_html(dashboard: dict[str, Any], path: str) -> None:
    spans = dashboard["timeline"]
    rows = "".join(
        f"<tr><td>{s['name']}</td><td>{s['status']}</td><td>{s.get('duration_ms')}</td></tr>\n"
        for s in spans
    )
    html = f"""<!DOCTYPE html>
<html><head><title>RepoMind Observability Dashboard</title></head>
<body><h1>RepoMind Observability Dashboard</h1>
<h2>Execution Timeline</h2>
<table border="1"><tr><th>Span</th><th>Status</th><th>Duration ms</th></tr>{rows}</table>
<h2>Metrics</h2><pre>{json.dumps(dashboard["metrics"], indent=2)}</pre>
<h2>Health</h2><pre>{json.dumps(dashboard["health"], indent=2)}</pre>
</body></html>"""
    Path(path).write_text(html, encoding="utf-8")


def to_json(dashboard: dict[str, Any], path: str) -> None:
    Path(path).write_text(json.dumps(dashboard, indent=2, default=str), encoding="utf-8")
