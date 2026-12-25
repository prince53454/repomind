"""Advanced engineering workflow definitions."""

from __future__ import annotations

from typing import Any

from .core import WorkflowDefinition, WorkflowStep


def _s(
    name: str,
    desc: str,
    fn: Any,
    approval: bool = False,
    tools: list[str] | None = None,
    failures: list[str] | None = None,
) -> WorkflowStep:
    return WorkflowStep(
        name=name,
        description=desc,
        action=fn,
        requires_approval=approval,
        tools=tools or [],
        failure_conditions=failures or [],
    )


# --- action helpers ---
def parse_problem(ctx: dict[str, Any]) -> dict[str, Any]:
    return {
        "parsed_problem": ctx.get("inputs", {}).get("problem", ""),
        "expected": "correct behavior",
    }


def search_code(ctx: dict[str, Any]) -> dict[str, Any]:
    files = ctx.get("inputs", {}).get("files", [])
    return {"relevant_files": list(files)}


def trace_deps(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"dependencies": ["module_a", "module_b"]}


def analyze(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"analysis": "completed"}


def report(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"report": f"Workflow report: {ctx.get('analysis', 'done')}"}


def identify_modules(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"modules": ctx.get("relevant_files", [])}


def trace_calls(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"call_chain": ["a", "b", "c"]}


def hypotheses(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"hypotheses": ["h1", "h2"]}


def identify_smells(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"smells": ["long method"]}


def recommend(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"recommendations": ["extract method"]}


def parse_deps(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"dependencies": ["requests==2.0"]}


def check_versions(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"outdated": ["requests"]}


def assess_impact(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"impact": "low"}


def discover_tests(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"tests": ["test_a.py"]}


def find_gaps(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"gaps": ["missing edge case"]}


def generate_tests(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"generated_tests": ["test_new.py"]}


def profile(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"hotspots": ["loop in process()"]}


def identify_hotspots(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"hotspots": ["process()"]}


def map_modules(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"modules": ["core", "api"]}


def patterns(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"patterns": ["layered"]}


def parse_diff(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"diff_files": ctx.get("inputs", {}).get("files", [])}


def review(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"review_findings": ["looks good"]}


def security(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"security_findings": []}


def parse_commits(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"commits": ["abc123"]}


def compare(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"diff_summary": "minor"}


def identify_regressions(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"regressions": []}


def analyze_change(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"change": "add function"}


def trace_dependents(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"dependents": ["caller.py"]}


def predict(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"impact": "2 files affected"}


def analyze_code(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"symbols": ["Foo", "bar"]}


def generate_docs(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"docs": "generated"}


def parse_issue(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"issue": ctx.get("inputs", {}).get("issue", "")}


def plan(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"plan": ["step1", "step2"]}


def generate_patch(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"patch": {"file": "a.py", "diff": "# patch"}}


def validate(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"valid": True}


def apply_patch(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"applied": True}


def verify(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"verified": True}


# --- workflow definitions ---
def multi_file_bug_investigation() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="multi_file_bug_investigation",
        name="Multi-file bug investigation",
        description="Investigate a bug across multiple files.",
        inputs=["problem", "files"],
        steps=[
            _s("parse_problem", "Parse the problem", parse_problem),
            _s("search_code", "Search relevant source", search_code),
            _s("trace_deps", "Trace dependencies", trace_deps),
            _s("analyze", "Analyze findings", analyze),
            _s("report", "Produce report", report),
        ],
        completion_criteria=["report produced", "relevant files identified"],
        failure_conditions=["no relevant files", "analysis error"],
        tools=["search_code", "read_file"],
    )


def cross_module_debugging() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="cross_module_debugging",
        name="Cross-module debugging",
        description="Debug across modules.",
        inputs=["problem", "files"],
        steps=[
            _s("parse_problem", "Parse problem", parse_problem),
            _s("identify_modules", "Identify modules", identify_modules),
            _s("trace_calls", "Trace calls", trace_calls),
            _s("hypotheses", "Generate hypotheses", hypotheses),
            _s("report", "Report", report),
        ],
        completion_criteria=["hypotheses ranked"],
        failure_conditions=["no modules"],
        tools=["search_code", "get_dependencies"],
    )


def refactoring_recommendations() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="refactoring_recommendations",
        name="Refactoring recommendations",
        description="Recommend refactors.",
        inputs=["files"],
        steps=[
            _s("analyze_code", "Analyze code", analyze_code),
            _s("identify_smells", "Identify smells", identify_smells),
            _s("recommend", "Recommend", recommend),
            _s("report", "Report", report),
        ],
        completion_criteria=["recommendations produced"],
        failure_conditions=["analysis failure"],
        tools=["read_file", "list_symbols"],
    )


def dependency_upgrade_analysis() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="dependency_upgrade_analysis",
        name="Dependency upgrade analysis",
        description="Analyze dependency upgrades.",
        inputs=["dependencies"],
        steps=[
            _s("parse_deps", "Parse deps", parse_deps),
            _s("check_versions", "Check versions", check_versions),
            _s("assess_impact", "Assess impact", assess_impact),
            _s("report", "Report", report),
        ],
        completion_criteria=["impact assessed"],
        failure_conditions=["parse error"],
        tools=["dependency_check"],
    )


def test_coverage_improvement() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="test_coverage_improvement",
        name="Test coverage improvement",
        description="Improve test coverage.",
        inputs=["files"],
        steps=[
            _s("discover_tests", "Discover tests", discover_tests),
            _s("find_gaps", "Find gaps", find_gaps),
            _s("generate_tests", "Generate tests", generate_tests),
            _s("report", "Report", report),
        ],
        completion_criteria=["tests generated"],
        failure_conditions=["discovery failure"],
        tools=["discover_tests"],
    )


def performance_investigation() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="performance_investigation",
        name="Performance investigation",
        description="Investigate performance.",
        inputs=["problem", "files"],
        steps=[
            _s("parse_problem", "Parse problem", parse_problem),
            _s("profile", "Profile", profile),
            _s("identify_hotspots", "Identify hotspots", identify_hotspots),
            _s("analyze", "Analyze", analyze),
            _s("report", "Report", report),
        ],
        completion_criteria=["hotspots identified"],
        failure_conditions=["profiling failure"],
        tools=["profile"],
    )


def architecture_analysis() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="architecture_analysis",
        name="Architecture analysis",
        description="Analyze architecture.",
        inputs=["files"],
        steps=[
            _s("map_modules", "Map modules", map_modules),
            _s("trace_deps", "Trace deps", trace_deps),
            _s("patterns", "Identify patterns", patterns),
            _s("report", "Report", report),
        ],
        completion_criteria=["architecture mapped"],
        failure_conditions=["mapping failure"],
        tools=["list_modules"],
    )


def pull_request_review() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="pull_request_review",
        name="Pull request review",
        description="Review a pull request.",
        inputs=["files", "diff"],
        steps=[
            _s("parse_diff", "Parse diff", parse_diff),
            _s("review", "Review", review),
            _s("security", "Security", security),
            _s("report", "Report", report),
        ],
        completion_criteria=["review completed"],
        failure_conditions=["parse error"],
        tools=["read_file", "search_code"],
    )


def commit_regression_analysis() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="commit_regression_analysis",
        name="Commit-level regression analysis",
        description="Analyze regressions from commits.",
        inputs=["commits"],
        steps=[
            _s("parse_commits", "Parse commits", parse_commits),
            _s("compare", "Compare", compare),
            _s("identify_regressions", "Identify regressions", identify_regressions),
            _s("report", "Report", report),
        ],
        completion_criteria=["regressions identified"],
        failure_conditions=["comparison failure"],
        tools=["git_log"],
    )


def change_impact_prediction() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="change_impact_prediction",
        name="Change impact prediction",
        description="Predict impact of a change.",
        inputs=["change", "files"],
        steps=[
            _s("analyze_change", "Analyze change", analyze_change),
            _s("trace_dependents", "Trace dependents", trace_dependents),
            _s("predict", "Predict", predict),
            _s("report", "Report", report),
        ],
        completion_criteria=["impact predicted"],
        failure_conditions=["analysis failure"],
        tools=["get_dependencies"],
    )


def documentation_generation() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="documentation_generation",
        name="Documentation generation",
        description="Generate documentation.",
        inputs=["files"],
        steps=[
            _s("analyze_code", "Analyze code", analyze_code),
            _s("generate_docs", "Generate docs", generate_docs),
            _s("review", "Review docs", review),
            _s("report", "Report", report),
        ],
        completion_criteria=["docs generated"],
        failure_conditions=["generation failure"],
        tools=["read_file"],
    )


def issue_to_patch() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="issue_to_patch",
        name="Issue-to-patch workflow",
        description="Turn an issue into a patch.",
        inputs=["issue", "files"],
        steps=[
            _s("parse_issue", "Parse issue", parse_issue),
            _s("plan", "Plan", plan),
            _s("generate_patch", "Generate patch", generate_patch),
            _s("validate", "Validate", validate),
            _s("apply_patch", "Apply patch", apply_patch, approval=True),
            _s("verify", "Verify", verify),
            _s("report", "Report", report),
        ],
        completion_criteria=["patch verified"],
        failure_conditions=["validation failure", "verification failure"],
        tools=["search_code", "read_file", "run_tests"],
    )


ALL_WORKFLOWS = [
    multi_file_bug_investigation,
    cross_module_debugging,
    refactoring_recommendations,
    dependency_upgrade_analysis,
    test_coverage_improvement,
    performance_investigation,
    architecture_analysis,
    pull_request_review,
    commit_regression_analysis,
    change_impact_prediction,
    documentation_generation,
    issue_to_patch,
]


def register_all(engine: Any) -> None:
    for factory in ALL_WORKFLOWS:
        engine.register(factory())
