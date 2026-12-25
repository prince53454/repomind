"""Safe static verification helpers for the Test lab.

These checks parse Python files without executing repository code. Test files
are discovered but marked ``not_executed`` because running untrusted project
tests requires a separate sandboxed runner.
"""

from __future__ import annotations

import ast
from pathlib import Path

from repomind_api.ingestion import is_safe_relative_path

IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".next",
    ".tox",
    "dist",
    "build",
    "vendor",
    "site-packages",
}
MAX_PYTHON_FILES = 300
MAX_TEST_FILES = 100
MAX_SOURCE_BYTES = 2 * 1024 * 1024


def discover_test_files(repo_root: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(repo_root.rglob("*")):
        if len(found) >= MAX_TEST_FILES:
            break
        if not path.is_file():
            continue
        parts = set(path.relative_to(repo_root).parts[:-1])
        if parts & IGNORED_DIRS:
            continue
        name = path.name
        rel = path.relative_to(repo_root).as_posix()
        if not is_safe_relative_path(rel):
            continue
        if (
            name.startswith("test_")
            or name.endswith(("_test.py", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx"))
            or name in {"test.js", "test.ts"}
        ):
            found.append(rel)
    return found


def check_python_syntax(repo_root: Path) -> tuple[list[dict[str, str | None]], int]:
    """Parse Python files without executing them.

    Returns rows with ``name``, ``status`` and ``error_message`` plus the count
    of files that were checked.
    """

    results: list[dict[str, str | None]] = []
    checked = 0
    for path in sorted(repo_root.rglob("*.py")):
        if checked >= MAX_PYTHON_FILES:
            break
        try:
            rel = path.relative_to(repo_root).as_posix()
        except ValueError:
            continue
        if set(Path(rel).parts[:-1]) & IGNORED_DIRS or not is_safe_relative_path(rel):
            continue
        if not path.is_file() or path.is_symlink():
            continue
        try:
            if path.stat().st_size > MAX_SOURCE_BYTES:
                continue
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw:
            results.append(
                {
                    "name": f"syntax:{rel}",
                    "status": "failed",
                    "error_message": "File contains NUL bytes and cannot be parsed as Python.",
                }
            )
            checked += 1
            continue
        source = raw.decode("utf-8", errors="replace")
        try:
            ast.parse(source, filename=rel)
            status = "passed"
            error_message = None
        except SyntaxError as exc:
            status = "failed"
            error_message = f"{exc.msg} (line {exc.lineno})"
        except ValueError as exc:
            status = "failed"
            error_message = str(exc)
        results.append({"name": f"syntax:{rel}", "status": status, "error_message": error_message})
        checked += 1
    return results, checked
