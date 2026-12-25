"""Human evaluation and blind comparisons."""

from __future__ import annotations

import random
from typing import Any


def blind_compare(outputs: dict[str, str], seed: int = 42) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    items = list(outputs.items())
    rng.shuffle(items)
    return [
        {"label": f"option_{i}", "system_hidden": name, "output": out}
        for i, (name, out) in enumerate(items)
    ]


def record_human_judgment(judgments: list[dict[str, Any]]) -> dict[str, int]:
    tally: dict[str, int] = {}
    for j in judgments:
        winner = j.get("winner")
        if winner:
            tally[winner] = tally.get(winner, 0) + 1
    return tally
