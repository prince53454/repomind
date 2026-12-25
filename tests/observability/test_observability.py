"""Tests for observability."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("packages/observability")))

from repomind_observability import (
    AccessPolicy,
    MetricsCollector,
    RetentionPolicy,
    StructuredLogger,
    Tracer,
    build_dashboard,
    redact_dict,
    to_html,
    to_json,
)


def test_tracer_span() -> None:
    tracer = Tracer()
    with tracer.span("op", {"key": "val"}) as span:
        tracer.add_event(span, "step", {"x": 1})
    exported = tracer.export()
    assert len(exported) == 1
    assert exported[0]["name"] == "op"
    assert exported[0]["status"] == "ok"
    assert exported[0]["duration_ms"] is not None


def test_tracer_error() -> None:
    tracer = Tracer()
    try:
        with tracer.span("op"):
            raise ValueError("boom")
    except ValueError:
        pass
    assert tracer.export()[0]["status"] == "error"


def test_metrics() -> None:
    m = MetricsCollector()
    m.increment("calls", 1)
    m.observe("latency", 10.0)
    m.set_gauge("active", 2)
    s = m.summary()
    assert s["counters"]["calls"] == 1
    assert s["histograms"]["latency"]["avg"] == 10.0
    assert s["gauges"]["active"] == 2


def test_logger_redaction() -> None:
    logger = StructuredLogger()
    entry = logger.info("hello", api_key="secret123", source_code="x" * 300)
    assert entry["fields"]["api_key"] == "[REDACTED]"
    assert "REDACTED" in entry["fields"]["source_code"]


def test_redact_dict() -> None:
    out = redact_dict({"password": "pw", "normal": "ok"})
    assert out["password"] == "[REDACTED]"
    assert out["normal"] == "ok"


def test_retention() -> None:
    import time

    rp = RetentionPolicy(max_age_seconds=10, max_records=2)
    records = [
        {"timestamp": time.time() - 100},
        {"timestamp": time.time()},
        {"timestamp": time.time()},
    ]
    out = rp.apply(records)
    assert len(out) == 2


def test_access_policy() -> None:
    ap = AccessPolicy()
    ap.assign("u1", "viewer")
    assert ap.can("u1", "read") is True
    assert ap.can("u1", "write") is False


def test_dashboard() -> None:
    tracer = Tracer()
    with tracer.span("op"):
        pass
    metrics = MetricsCollector()
    metrics.increment("calls")
    dash = build_dashboard(tracer, metrics, [])
    assert "timeline" in dash
    assert "health" in dash
    with tempfile.TemporaryDirectory() as d:
        html_path = os.path.join(d, "dash.html")
        json_path = os.path.join(d, "dash.json")
        to_html(dash, html_path)
        to_json(dash, json_path)
        assert os.path.exists(html_path)
        assert os.path.exists(json_path)
