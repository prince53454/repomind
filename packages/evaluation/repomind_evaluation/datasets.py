"""Curated evaluation datasets."""

from __future__ import annotations

from .types import EvalTask

SWE_BENCH_STYLE: list[EvalTask] = [
    EvalTask(
        id="sb-1",
        category="bug_fix",
        description="Fix off-by-one in pagination",
        repository="example/repo",
        issue="Pagination returns one extra item on last page",
        expected_files=["pagination.py"],
        expected_root_cause="off by one in slice end",
        expected_patch_files=["pagination.py"],
        tests=["test_pagination.py"],
    ),
    EvalTask(
        id="sb-2",
        category="bug_fix",
        description="Fix null dereference in auth",
        repository="example/repo",
        issue="Login crashes when user has no profile",
        expected_files=["auth.py", "profile.py"],
        expected_root_cause="missing null check",
        expected_patch_files=["auth.py"],
        tests=["test_auth.py"],
    ),
    EvalTask(
        id="sb-3",
        category="bug_fix",
        description="Fix broken import",
        repository="example/repo",
        issue="ImportError on startup",
        expected_files=["main.py", "utils.py"],
        expected_root_cause="circular import",
        expected_patch_files=["main.py"],
        tests=["test_imports.py"],
    ),
]


def all_tasks() -> list[EvalTask]:
    return list(SWE_BENCH_STYLE)
