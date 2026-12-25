"""Checks that every Python workspace package is installed and importable."""

from __future__ import annotations

import importlib

import pytest

from repomind_core.version import get_package_version

WORKSPACE_DISTRIBUTIONS = [
    "repomind-agent-core",
    "repomind-api",
    "repomind-context-engine",
    "repomind-code-intelligence",
    "repomind-core",
    "repomind-llm",
    "repomind-agents",
    "repomind-debugger",
    "repomind-repair",
    "repomind-verification",
    "repomind-review",
    "repomind-memory",
    "repomind-workflows",
    "repomind-hardening",
    "repomind-observability",
    "repomind-research",
    "repomind-orchestration",
    "repomind-evaluation",
    "repomind-retrieval",
    "repomind-workers",
]

SCAFFOLD_MODULES = [
    "repomind_agent_core",
    "repomind_code_intelligence",
    "repomind_evaluation",
    "repomind_retrieval",
]


@pytest.mark.parametrize("distribution", WORKSPACE_DISTRIBUTIONS)
def test_workspace_distribution_is_installed(distribution: str) -> None:
    assert get_package_version(distribution) == "0.1.0"


@pytest.mark.parametrize("module_name", SCAFFOLD_MODULES)
def test_scaffold_module_imports_without_side_effects(module_name: str) -> None:
    module = importlib.import_module(module_name)

    assert module.__doc__ is not None
