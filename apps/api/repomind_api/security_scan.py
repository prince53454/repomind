"""Deterministic static security scanner over indexed code chunks.

The scanner looks for common high-signal patterns (hardcoded secrets, unsafe
dynamic execution, weak cryptography, disabled TLS verification and similar).
It reports every finding with a severity, description, line reference and
remediation. Findings are signals for review, not confirmed exploits.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

MAX_FINDINGS = 500
MAX_CHUNK_SCAN_CHARS = 20000
SKIP_PATH_SUFFIXES = (
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "uv.lock",
    "Cargo.lock",
    ".min.js",
    ".min.css",
    ".map",
)
PLACEHOLDER_VALUES = (
    "example",
    "changeme",
    "change-me",
    "your_",
    "your-",
    "placeholder",
    "dummy",
    "sample",
    "fake",
    "redacted",
    "notreal",
    "<",
    "{",
    "$",
)
DOC_AND_TEST_SEGMENTS = {
    "test",
    "tests",
    "__tests__",
    "docs",
    "docs_src",
    "doc",
    "examples",
    "example",
    "fixtures",
    "testdata",
}


@dataclass(frozen=True)
class SecurityRule:
    code: str
    pattern: re.Pattern[str]
    title: str
    severity: str
    description: str
    recommendation: str
    skip_if_placeholder: bool = False
    skip_in_tests_and_docs: bool = False


@dataclass(frozen=True)
class FindingDraft:
    title: str
    severity: str
    description: str
    recommendation: str
    file_id: uuid.UUID | None
    category: str = "security"


RULES: tuple[SecurityRule, ...] = (
    SecurityRule(
        code="aws-access-key",
        pattern=re.compile(r"AKIA[0-9A-Z]{16}"),
        title="Hardcoded AWS access key",
        severity="critical",
        description="An AWS access key id appears directly in source code.",
        recommendation=(
            "Remove the key, rotate it in AWS IAM, and load credentials from a secret manager."
        ),
    ),
    SecurityRule(
        code="private-key",
        pattern=re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
        title="Private key material committed",
        severity="critical",
        description="A private key block appears in repository content.",
        recommendation="Remove and rotate the key. Store private keys outside the repository.",
    ),
    SecurityRule(
        code="github-token",
        pattern=re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
        title="Hardcoded GitHub token",
        severity="critical",
        description="A GitHub access token appears in repository content.",
        recommendation=(
            "Revoke the token in GitHub settings and inject it through environment secrets."
        ),
    ),
    SecurityRule(
        code="hardcoded-credential",
        pattern=re.compile(
            r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)"
            r"\b\s*[:=]\s*[\"'][^\"']{8,}[\"']"
        ),
        title="Possible hardcoded credential",
        severity="high",
        description="A credential-like assignment uses a literal string value.",
        recommendation=(
            "Move the value to a secret store or environment variable and rotate it if it is real."
        ),
        skip_if_placeholder=True,
        skip_in_tests_and_docs=True,
    ),
    SecurityRule(
        code="dynamic-execution",
        pattern=re.compile(r"(?<![.\w])(?:eval|exec)\s*\("),
        title="Dynamic code execution",
        severity="high",
        description="eval or exec is called on dynamic input.",
        recommendation="Replace dynamic execution with explicit parsing or dispatch tables.",
        skip_in_tests_and_docs=True,
    ),
    SecurityRule(
        code="unsafe-deserialization",
        pattern=re.compile(r"\b(?:pickle|cPickle|dill)\.loads?\s*\("),
        title="Unsafe deserialization",
        severity="high",
        description="pickle-style deserialization can execute arbitrary code for crafted input.",
        recommendation="Use JSON or another data-only format, and never unpickle untrusted data.",
    ),
    SecurityRule(
        code="subprocess-shell",
        pattern=re.compile(
            r"\bsubprocess\.(?:run|Popen|call|check_call|check_output)\s*\("
            r"[^)\n]*\bshell\s*=\s*True"
        ),
        title="Subprocess with shell enabled",
        severity="high",
        description="A subprocess call uses shell=True.",
        recommendation=(
            "Pass an argument list without a shell and validate all user-controlled input."
        ),
    ),
    SecurityRule(
        code="os-system",
        pattern=re.compile(r"\bos\.system\s*\("),
        title="Command execution through os.system",
        severity="high",
        description="os.system runs a command through the system shell.",
        recommendation="Use subprocess with an argument list and shell=False.",
    ),
    SecurityRule(
        code="sql-f-string",
        pattern=re.compile(r"\.(?:execute|executemany)\s*\(\s*f[\"']"),
        title="SQL query built with string formatting",
        severity="medium",
        description=(
            "A query is built with an f-string before execution, which can enable SQL injection."
        ),
        recommendation="Use parameterized queries or bound parameters.",
        skip_in_tests_and_docs=True,
    ),
    SecurityRule(
        code="sql-string-format",
        pattern=re.compile(r"\.(?:execute|executemany)\s*\(\s*[\"'][^\"']*[\"']\s*(?:%|\+)"),
        title="SQL query concatenated from strings",
        severity="medium",
        description="A query is assembled by concatenation or percent formatting before execution.",
        recommendation="Use parameterized queries or bound parameters.",
        skip_in_tests_and_docs=True,
    ),
    SecurityRule(
        code="tls-verify-disabled",
        pattern=re.compile(r"\bverify\s*=\s*False\b"),
        title="TLS certificate verification disabled",
        severity="medium",
        description="An HTTP client call disables TLS certificate verification.",
        recommendation=(
            "Keep verification enabled and configure a trust store when a custom CA is needed."
        ),
    ),
    SecurityRule(
        code="yaml-unsafe-load",
        pattern=re.compile(r"\byaml\.load\s*\((?![^)\n]*Loader)"),
        title="Unsafe YAML load",
        severity="medium",
        description="yaml.load is called without an explicit safe Loader.",
        recommendation="Use yaml.safe_load or pass an explicit SafeLoader.",
    ),
    SecurityRule(
        code="weak-hash",
        pattern=re.compile(r"\bhashlib\.(?:md5|sha1)\s*\("),
        title="Weak hash algorithm",
        severity="low",
        description="MD5 or SHA-1 is used through hashlib.",
        recommendation=(
            "Use SHA-256 or stronger. Use a password hash such as Argon2 or bcrypt for passwords."
        ),
    ),
    SecurityRule(
        code="debug-enabled",
        pattern=re.compile(r"\bDEBUG\s*=\s*True\b"),
        title="Debug mode enabled",
        severity="low",
        description="A debug flag is set to True in source code.",
        recommendation=(
            "Drive debug mode from environment configuration and keep it off in production."
        ),
        skip_in_tests_and_docs=True,
    ),
)

_COMMENT_PREFIXES = ("#", "//", "/*", "*", "--")


def _should_skip_path(path: str) -> bool:
    lowered = path.lower()
    return any(lowered.endswith(suffix.lower()) for suffix in SKIP_PATH_SUFFIXES)


def _looks_like_placeholder(line: str) -> bool:
    lowered = line.lower()
    return any(token in lowered for token in PLACEHOLDER_VALUES)


def _is_docs_or_test_path(path: str) -> bool:
    normalized = path.replace("\\", "/").lower()
    parts = normalized.split("/")
    if any(part in DOC_AND_TEST_SEGMENTS for part in parts[:-1]):
        return True
    name = parts[-1] if parts else ""
    return name.startswith("test_") or name.endswith(
        ("_test.py", ".test.ts", ".test.tsx", ".spec.ts")
    )


def scan_chunks(chunks: list[object]) -> list[FindingDraft]:
    """Scan code chunk rows and return deduplicated finding drafts."""

    findings: list[FindingDraft] = []
    seen: set[tuple[str, str, int | None]] = set()
    for chunk in chunks:
        content = str(getattr(chunk, "content", "") or "")
        if not content:
            continue
        file_obj = getattr(chunk, "file", None)
        file_path = str(
            getattr(chunk, "file_path", None)
            or getattr(file_obj, "path", "")
            or getattr(chunk, "symbol_name", "")
            or ""
        )
        if _should_skip_path(file_path):
            continue
        file_id = getattr(chunk, "file_id", None)
        start_line = getattr(chunk, "start_line", None) or 1
        file_language = str(getattr(chunk, "language", "") or "")
        if file_language == "markdown":
            continue
        docs_or_test = _is_docs_or_test_path(file_path)
        scan_text = content[:MAX_CHUNK_SCAN_CHARS]
        for offset, line_text in enumerate(scan_text.splitlines()):
            stripped = line_text.strip()
            if not stripped or stripped.startswith(_COMMENT_PREFIXES):
                continue
            for rule in RULES:
                if rule.skip_in_tests_and_docs and docs_or_test:
                    continue
                if rule.code != "hardcoded-credential" and stripped.startswith(('"', "'")):
                    continue
                if not rule.pattern.search(line_text):
                    continue
                if rule.skip_if_placeholder and _looks_like_placeholder(line_text):
                    continue
                line_no = int(start_line) + offset
                dedupe = (file_path, rule.code, line_no)
                if dedupe in seen:
                    continue
                seen.add(dedupe)
                snippet = stripped[:220]
                findings.append(
                    FindingDraft(
                        title=rule.title,
                        severity=rule.severity,
                        description=(f"{rule.description} Evidence at line {line_no}: {snippet}"),
                        recommendation=rule.recommendation,
                        file_id=file_id,
                        category=rule.code,
                    )
                )
                if len(findings) >= MAX_FINDINGS:
                    return findings
    return findings


def severity_counts(findings: list[FindingDraft]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts
