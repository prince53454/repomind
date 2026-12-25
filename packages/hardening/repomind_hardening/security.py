"""Security utilities: prompt injection, malicious content, secrets."""

from __future__ import annotations

import os
import re
from typing import Any

PROMPT_INJECTION_PATTERNS = [
    r"ignore previous instructions",
    r"disregard all prior",
    r"system:\s*you are",
    r"reveal (the )?system prompt",
    r"act as (an? )?unrestricted",
]

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9]{20,}",
    r"AKIA[0-9A-Z]{16}",
    r"ghp_[A-Za-z0-9]{36}",
    r"-----BEGIN (RSA |EC )?PRIVATE KEY-----",
]


def detect_prompt_injection(text: str) -> list[str]:
    hits: list[str] = []
    lower = text.lower()
    for pat in PROMPT_INJECTION_PATTERNS:
        if re.search(pat, lower):
            hits.append(pat)
    return hits


def scan_secrets(text: str) -> list[str]:
    hits: list[str] = []
    for pat in SECRET_PATTERNS:
        if re.search(pat, text):
            hits.append(pat)
    return hits


def scan_malicious_repo(repo_root: str) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    for root, _, files in os.walk(repo_root):
        for fn in files:
            path = os.path.join(root, fn)
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except OSError:
                continue
            # dangerous patterns
            if "eval(" in content or "exec(" in content:
                findings.append({"file": path, "issue": "eval/exec usage"})
            if "os.system" in content or ("subprocess.call" in content and "shell=True" in content):
                findings.append({"file": path, "issue": "shell command execution"})
            secrets = scan_secrets(content)
            if secrets:
                findings.append({"file": path, "issue": "possible secret", "patterns": secrets})
            inj = detect_prompt_injection(content)
            if inj:
                findings.append(
                    {"file": path, "issue": "prompt injection content", "patterns": inj}
                )
    return {"findings": findings, "count": len(findings)}
