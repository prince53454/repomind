"""Metrics tracking."""

from __future__ import annotations

from collections import defaultdict
from typing import Any


class MetricsCollector:
    def __init__(self) -> None:
        self.counters: dict[str, float] = defaultdict(float)
        self.histograms: dict[str, list[float]] = defaultdict(list)
        self.gauges: dict[str, float] = {}

    def increment(
        self, name: str, value: float = 1.0, labels: dict[str, str] | None = None
    ) -> None:
        key = self._key(name, labels)
        self.counters[key] += value

    def observe(self, name: str, value: float, labels: dict[str, str] | None = None) -> None:
        key = self._key(name, labels)
        self.histograms[key].append(value)

    def set_gauge(self, name: str, value: float, labels: dict[str, str] | None = None) -> None:
        key = self._key(name, labels)
        self.gauges[key] = value

    def _key(self, name: str, labels: dict[str, str] | None) -> str:
        if not labels:
            return name
        return name + "|" + ",".join(f"{k}={v}" for k, v in sorted(labels.items()))

    def summary(self) -> dict[str, Any]:
        out: dict[str, Any] = {"counters": dict(self.counters), "gauges": dict(self.gauges)}
        hist_summary = {}
        for k, vals in self.histograms.items():
            if vals:
                hist_summary[k] = {
                    "count": len(vals),
                    "sum": sum(vals),
                    "min": min(vals),
                    "max": max(vals),
                    "avg": sum(vals) / len(vals),
                }
        out["histograms"] = hist_summary
        return out
