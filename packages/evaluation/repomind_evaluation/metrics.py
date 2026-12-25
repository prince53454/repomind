"""Evaluation metrics."""

from __future__ import annotations

from .types import EvalTask, TaskResult


def recall_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    if not relevant:
        return 0.0
    top = set(retrieved[:k])
    return len(top & set(relevant)) / len(relevant)


def mrr(retrieved: list[str], relevant: list[str]) -> float:
    rel = set(relevant)
    for i, item in enumerate(retrieved, start=1):
        if item in rel:
            return 1.0 / i
    return 0.0


def precision_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = retrieved[:k]
    if not top:
        return 0.0
    return sum(1 for x in top if x in set(relevant)) / len(top)


def root_cause_accuracy(results: list[TaskResult], tasks: list[EvalTask]) -> float:
    if not results:
        return 0.0
    task_map = {t.id: t for t in tasks}
    correct = 0
    total = 0
    for r in results:
        t = task_map.get(r.task_id)
        if t is None or not t.expected_root_cause:
            continue
        total += 1
        if t.expected_root_cause.lower() in r.root_cause.lower():
            correct += 1
    return correct / total if total else 0.0


def patch_acceptance_rate(results: list[TaskResult]) -> float:
    if not results:
        return 0.0
    accepted = sum(1 for r in results if r.patch_files)
    return accepted / len(results)


def resolved_issue_rate(results: list[TaskResult]) -> float:
    if not results:
        return 0.0
    return sum(1 for r in results if r.resolved) / len(results)


def regression_rate(results: list[TaskResult]) -> float:
    if not results:
        return 0.0
    return sum(1 for r in results if r.regression) / len(results)


def test_pass_rate(results: list[TaskResult]) -> float:
    if not results:
        return 0.0
    return sum(r.test_pass_rate for r in results) / len(results)


def avg_latency(results: list[TaskResult]) -> float:
    if not results:
        return 0.0
    return sum(r.latency_ms for r in results) / len(results)


def total_tokens(results: list[TaskResult]) -> int:
    return sum(r.tokens for r in results)


def total_cost(results: list[TaskResult]) -> float:
    return sum(r.cost for r in results)


def hallucination_rate(results: list[TaskResult]) -> float:
    if not results:
        return 0.0
    return sum(1 for r in results if r.hallucinated) / len(results)


def compute_all(results: list[TaskResult], tasks: list[EvalTask]) -> dict[str, float]:
    rc_files = []
    for r in results:
        t = next((x for x in tasks if x.id == r.task_id), None)
        if t:
            rc_files.append((r, t))
    recalls = [recall_at_k(r.retrieved_files, t.expected_files, 5) for r, t in rc_files]
    mrrs = [mrr(r.retrieved_files, t.expected_files) for r, t in rc_files]
    precs = [precision_at_k(r.retrieved_files, t.expected_files, 5) for r, t in rc_files]
    return {
        "recall@5": (sum(recalls) / len(recalls)) if recalls else 0.0,
        "mrr": (sum(mrrs) / len(mrrs)) if mrrs else 0.0,
        "precision@5": (sum(precs) / len(precs)) if precs else 0.0,
        "root_cause_accuracy": root_cause_accuracy(results, tasks),
        "patch_acceptance": patch_acceptance_rate(results),
        "resolved_issue_rate": resolved_issue_rate(results),
        "regression_rate": regression_rate(results),
        "test_pass_rate": test_pass_rate(results),
        "avg_latency_ms": avg_latency(results),
        "total_tokens": float(total_tokens(results)),
        "total_cost": total_cost(results),
        "hallucination_rate": hallucination_rate(results),
    }
