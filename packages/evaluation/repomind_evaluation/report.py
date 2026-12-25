"""Evaluation report and dashboard."""

from __future__ import annotations

import json
from pathlib import Path

from .types import SystemComparison


def to_json(comparison: SystemComparison, path: str) -> None:
    data = {
        "systems": comparison.systems,
        "metrics": comparison.metrics,
        "results": {k: [r.to_dict() for r in v] for k, v in comparison.results.items()},
    }
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")


def to_html(comparison: SystemComparison, path: str) -> None:
    rows = ""
    for system in comparison.systems:
        m = comparison.metrics.get(system, {})
        rows += (
            f"<tr><td>{system}</td>" + "".join(f"<td>{m.get(k, 0):.3f}</td>" for k in m) + "</tr>\n"
        )
    headers = "".join(
        f"<th>{k}</th>"
        for k in (comparison.metrics[comparison.systems[0]] if comparison.systems else {})
    )
    html = f"""<!DOCTYPE html>
<html><head><title>RepoMind Evaluation Dashboard</title></head>
<body><h1>RepoMind Evaluation Dashboard</h1>
<table border="1"><tr><th>System</th>{headers}</tr>
{rows}</table>
<p>Limitations: adapters are illustrative; real benchmark results require execution.</p>
</body></html>"""
    Path(path).write_text(html, encoding="utf-8")


def summary(comparison: SystemComparison) -> str:
    lines = []
    for system in comparison.systems:
        m = comparison.metrics.get(system, {})
        lines.append(
            f"{system}: resolved={m.get('resolved_issue_rate', 0):.2f} recall@5={m.get('recall@5', 0):.2f}"  # noqa: E501
        )
    return "\n".join(lines)
