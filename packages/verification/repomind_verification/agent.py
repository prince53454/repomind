"""Automated testing and verification agent."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from .schemas import CheckResult, TestResult, TestStatus, VerificationReport


class VerificationAgent:
    def __init__(self, llm_gateway: Any = None) -> None:
        self.llm = llm_gateway

    def detect_framework(self, repo_root: str) -> str:
        root = Path(repo_root)
        if (root / "pytest.ini").exists() or (root / "pyproject.toml").exists():
            # check for pytest in pyproject
            try:
                text = (root / "pyproject.toml").read_text(encoding="utf-8")
                if "pytest" in text:
                    return "pytest"
            except OSError:
                pass
        if list(root.glob("**/test_*.py")) or list(root.glob("**/*_test.py")):
            return "pytest"
        if (root / "package.json").exists():
            try:
                data = json.loads((root / "package.json").read_text(encoding="utf-8"))
                if "jest" in json.dumps(data):
                    return "jest"
            except (OSError, json.JSONDecodeError):
                pass
            return "npm"
        if list(root.glob("**/*Test.java")):
            return "junit"
        return "unknown"

    def discover_tests(self, repo_root: str) -> list[str]:
        root = Path(repo_root)
        found: list[str] = []
        for pattern in ("test_*.py", "*_test.py", "tests/**/*.py"):
            found.extend(str(p.relative_to(root)) for p in root.glob(pattern))
        # dedupe
        seen = set()
        out = []
        for f in found:
            if f not in seen:
                seen.add(f)
                out.append(f)
        return out

    def select_tests(self, repo_root: str, changed_files: list[str] | None = None) -> list[str]:
        all_tests = self.discover_tests(repo_root)
        if not changed_files:
            return all_tests
        # simple: include tests whose name contains a changed module name
        selected = []
        changed_stems = {Path(f).stem for f in changed_files}
        for t in all_tests:
            stem = Path(t).stem
            if any(cs in t or cs in stem for cs in changed_stems):
                selected.append(t)
        if not selected:
            selected = all_tests
        return selected

    def _copy_repo(self, repo_root: str) -> str:
        tmp = tempfile.mkdtemp(prefix="repomind_verify_")
        dest = os.path.join(tmp, "repo")
        shutil.copytree(repo_root, dest, dirs_exist_ok=True)
        # remove .git maybe keep
        return dest

    def _run_command(
        self, cmd: list[str], cwd: str, timeout: int = 120
    ) -> tuple[str, str, int | None, float, str]:
        start = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
            duration = (time.perf_counter() - start) * 1000
            return proc.stdout, proc.stderr, proc.returncode, duration, "executed"
        except subprocess.TimeoutExpired as exc:
            duration = (time.perf_counter() - start) * 1000
            return str(exc.stdout or ""), str(exc.stderr or ""), None, duration, "timed_out"
        except Exception as exc:
            duration = (time.perf_counter() - start) * 1000
            return "", str(exc), None, duration, "blocked"

    def run_syntax_checks(self, repo_root: str) -> list[CheckResult]:
        results: list[CheckResult] = []
        for py_file in Path(repo_root).rglob("*.py"):
            rel = str(py_file.relative_to(repo_root))
            stdout, stderr, code, dur, state = self._run_command(
                [sys.executable, "-m", "py_compile", str(py_file)], cwd=repo_root, timeout=60
            )
            status = (
                TestStatus.PASSED
                if code == 0
                else (
                    TestStatus.TIMED_OUT
                    if state == "timed_out"
                    else (TestStatus.BLOCKED if state == "blocked" else TestStatus.FAILED)
                )
            )
            if state == "not_executed":
                status = TestStatus.NOT_EXECUTED
            results.append(
                CheckResult(
                    name=f"syntax:{rel}",
                    status=status,
                    stdout=stdout,
                    stderr=stderr,
                    exit_code=code,
                    duration_ms=dur,
                )
            )
        return results

    def run_type_checks(self, repo_root: str) -> list[CheckResult]:
        # run mypy if available
        results: list[CheckResult] = []
        stdout, stderr, code, dur, state = self._run_command(
            [sys.executable, "-m", "mypy", "."], cwd=repo_root, timeout=300
        )
        if state == "blocked":
            status = TestStatus.BLOCKED
        elif state == "timed_out":
            status = TestStatus.TIMED_OUT
        elif code is None:
            status = TestStatus.NOT_EXECUTED
        else:
            status = TestStatus.PASSED if code == 0 else TestStatus.FAILED
        results.append(
            CheckResult(
                name="type:mypy",
                status=status,
                stdout=stdout,
                stderr=stderr,
                exit_code=code,
                duration_ms=dur,
            )
        )
        return results

    def run_lint_checks(self, repo_root: str) -> list[CheckResult]:
        results: list[CheckResult] = []
        stdout, stderr, code, dur, state = self._run_command(
            [sys.executable, "-m", "ruff", "check", "."], cwd=repo_root, timeout=300
        )
        if state == "blocked":
            status = TestStatus.BLOCKED
        elif state == "timed_out":
            status = TestStatus.TIMED_OUT
        elif code is None:
            status = TestStatus.NOT_EXECUTED
        else:
            status = TestStatus.PASSED if code == 0 else TestStatus.FAILED
        results.append(
            CheckResult(
                name="lint:ruff",
                status=status,
                stdout=stdout,
                stderr=stderr,
                exit_code=code,
                duration_ms=dur,
            )
        )
        return results

    def run_tests(
        self, repo_root: str, selected: list[str], timeout: int = 300
    ) -> list[TestResult]:
        results: list[TestResult] = []
        fw = self.detect_framework(repo_root)
        if fw == "pytest":
            cmd = [sys.executable, "-m", "pytest", "-q", *selected]
        elif fw == "npm":
            cmd = ["npm", "test"]
        else:
            cmd = [sys.executable, "-m", "pytest", "-q"]
        stdout, stderr, code, dur, state = self._run_command(cmd, cwd=repo_root, timeout=timeout)
        # parse: single aggregate result; create one TestResult per selected? We'll create aggregate
        if state == "timed_out":
            status = TestStatus.TIMED_OUT
        elif state == "blocked":
            status = TestStatus.BLOCKED
        elif code is None:
            status = TestStatus.NOT_EXECUTED
        else:
            status = TestStatus.PASSED if code == 0 else TestStatus.FAILED
        for name in selected or ["all"]:
            results.append(
                TestResult(
                    name=name,
                    status=status,
                    stdout=stdout,
                    stderr=stderr,
                    exit_code=code,
                    duration_ms=dur,
                    framework=fw,
                )
            )
        # never label unexecuted as passed
        if state != "executed":
            for r in results:
                if r.status == TestStatus.PASSED:
                    r.status = TestStatus.NOT_EXECUTED
        return results

    def generate_regression_tests(self, context: dict[str, Any]) -> list[str]:
        if self.llm is None:
            return []
        try:
            import asyncio

            from repomind_llm import CompletionRequest, Message, Role

            prompt = "Generate regression test code suggestions as a JSON list of strings."
            req = CompletionRequest(
                messages=[
                    Message(role=Role.SYSTEM, content=prompt),
                    Message(role=Role.USER, content=json.dumps(context)),
                ],
                task="code_generation",
                temperature=0.2,
                response_format={"type": "json_object"},
            )
            resp = asyncio.run(self.llm.complete(req))
            data = json.loads(resp.content or "{}")
            tests = data.get("tests", [])
            return [str(t) for t in tests] if isinstance(tests, list) else []
        except Exception:
            return []

    def analyze_failures(self, report: VerificationReport) -> str:
        failed = [r for r in report.test_results if r.status == TestStatus.FAILED]
        if not failed:
            return "No test failures detected."
        if self.llm is None:
            return f"{len(failed)} test(s) failed."
        try:
            import asyncio

            from repomind_llm import CompletionRequest, Message, Role

            prompt = "Analyze test failures and explain likely cause. Return plain text."
            req = CompletionRequest(
                messages=[
                    Message(role=Role.SYSTEM, content=prompt),
                    Message(
                        role=Role.USER,
                        content=json.dumps(
                            [{"name": r.name, "stderr": r.stderr[:2000]} for r in failed]
                        ),
                    ),
                ],
                task="debugging",
                temperature=0.2,
            )
            resp = asyncio.run(self.llm.complete(req))
            return resp.content or ""
        except Exception:
            return f"{len(failed)} test(s) failed."

    def verify(
        self,
        repo_root: str,
        changed_files: list[str] | None = None,
        baseline: bool = True,
        patched_root: str | None = None,
        timeout: int = 300,
        persist_path: str | None = None,
    ) -> VerificationReport:
        framework = self.detect_framework(repo_root)
        discovered = self.discover_tests(repo_root)
        selected = self.select_tests(repo_root, changed_files)

        report = VerificationReport(
            framework=framework, discovered_tests=discovered, selected_tests=selected
        )

        # isolated copy for patched run
        work_root = patched_root or repo_root
        isolated = self._copy_repo(work_root)
        try:
            report.syntax_checks = self.run_syntax_checks(isolated)
            report.type_checks = self.run_type_checks(isolated)
            report.lint_checks = self.run_lint_checks(isolated)
            report.test_results = self.run_tests(isolated, selected, timeout=timeout)
        finally:
            shutil.rmtree(os.path.dirname(isolated), ignore_errors=True)

        # baseline comparison
        if baseline and patched_root:
            base_isolated = self._copy_repo(repo_root)
            try:
                base_results = self.run_tests(base_isolated, selected, timeout=timeout)
            finally:
                shutil.rmtree(os.path.dirname(base_isolated), ignore_errors=True)
            base_passed = sum(1 for r in base_results if r.status == TestStatus.PASSED)
            patched_passed = sum(1 for r in report.test_results if r.status == TestStatus.PASSED)
            report.baseline_comparison = {
                "baseline_passed": base_passed,
                "patched_passed": patched_passed,
                "baseline_total": len(base_results),
                "patched_total": len(report.test_results),
            }

        report.failure_analysis = self.analyze_failures(report)
        # repair supported if all selected tests passed and no syntax failures
        tests_ok = (
            all(r.status == TestStatus.PASSED for r in report.test_results)
            if report.test_results
            else False
        )
        syntax_ok = (
            all(c.status == TestStatus.PASSED for c in report.syntax_checks)
            if report.syntax_checks
            else True
        )
        report.repair_supported = bool(tests_ok and syntax_ok and len(report.test_results) > 0)
        report.summary = (
            f"Framework={framework}; tests={len(report.test_results)}; "
            f"passed={sum(1 for r in report.test_results if r.status == TestStatus.PASSED)}; "
            f"repair_supported={report.repair_supported}"
        )

        if persist_path:
            with contextlib.suppress(OSError):
                Path(persist_path).write_text(report.to_json(), encoding="utf-8")
        return report
