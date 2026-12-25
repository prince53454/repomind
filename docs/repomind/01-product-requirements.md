# 01. Product Requirements Document

| Field | Value |
| --- | --- |
| Status | Design only. No feature described here exists yet. |
| Version | 0.1 |
| Related | [02 Requirements](02-requirements.md), [18 Milestones](18-milestones-and-acceptance.md) |

## 1. Problem statement

Software engineers lose time when they must understand code they did not write.
This work includes finding where a bug starts, tracing calls across files,
reproducing the failure, choosing a safe repair, and proving that the repair
does not break other behavior.

General chat assistants can read selected files and suggest edits. They usually
cannot see the whole repository, trace dependencies in a structured way, run
the project's tests in a safe place, or show that a proposed change fixes the
reported failure. The result is a suggestion that a human must still verify,
often from the start.

RepoMind addresses this gap with three linked abilities:

1. **Repository understanding:** an indexed, queryable model of code, tests and
   dependencies.
2. **Evidence-based investigation:** a bounded agent workflow that states
   hypotheses and links each claim to code or test results.
3. **Executable verification:** isolated test runs that compare the base
   snapshot with the patched snapshot, and a result label computed from those
   runs.

## 2. Product vision

RepoMind is a self-hosted engineering partner that turns a bug report into a
reviewable, test-backed repair proposal. It shows its evidence and its limits.
When it cannot reproduce a bug or cannot verify a repair, it says so instead of
claiming success.

### Product principles

| Principle | What it means in practice |
| --- | --- |
| Evidence first | Every root-cause claim points to code, a test result or a log. |
| Verification over assertion | A model may propose a patch, but tests and a policy engine accept it. |
| Bounded autonomy | Every run has limits on steps, time, tokens and sandbox use. |
| Safe by default | Untrusted code runs with no network, limited resources and no host secrets. |
| Private by default | Local models process code unless an administrator enables a hosted model. |
| Honest failure | `unverified`, `cannot_reproduce` and `partially_verified` are normal results. |
| Human control | The user decides what leaves RepoMind. v1 does not push or merge. |
| Open and portable | Core features work with open-source software and no paid API. |

## 3. Target users

| Persona | Context | Main needs |
| --- | --- | --- |
| Maintainer | Owns an open-source or internal repository. | Triage bug reports, get a reproducible fix and tests, save review time. |
| Application developer | Works in a large or unfamiliar codebase. | Locate the cause quickly, understand dependency impact, get a verified patch draft. |
| Engineering lead | Owns quality and delivery for a team. | Reduce mean time to repair, enforce evidence, see cost and risk per run. |
| Platform or security engineer | Runs self-hosted internal tools. | Deploy on owned infrastructure, control model endpoints, isolate untrusted code, audit actions. |
| AI engineer or evaluator | Improves agent quality. | Re-run benchmark tasks, compare prompts and models, inspect failures. |

Primary buyer for a self-hosted team: an engineering leader or platform team that
can provide compute and a Linux host. Primary daily user: a maintainer or
application developer.

## 4. Jobs to be done

| ID | When... | I want to... | So that... |
| --- | --- | --- | --- |
| JTBD-1 | I inherit or open an unfamiliar repository | search code and trace dependencies quickly | I can understand where a behavior lives. |
| JTBD-2 | I receive a bug report with weak details | turn it into hypotheses and an evidence-backed root cause | I know what to fix and why. |
| JTBD-3 | I have a suspected root cause | get a focused patch and tests | I can review a concrete change. |
| JTBD-4 | I have a candidate patch | run tests in isolation and compare base with patched behavior | I know whether the failure is fixed and regressions are absent. |
| JTBD-5 | I need to share a result | get a report, diff and test evidence | a reviewer can judge the change without rerunning the whole investigation. |
| JTBD-6 | I operate the platform | limit spend, network access, data exposure and concurrency | the platform is safe to run for my team. |

## 5. Product scope

### 5.1 v1 capabilities

| Capability | v1 behavior | Not in v1 |
| --- | --- | --- |
| Repository connection | Connect a public HTTPS Git URL, or a private HTTPS URL with a stored access token. Select branch or commit. | SSH keys, GitHub App, multi-repository builds. |
| Snapshots | Immutable commit capture. Incremental refresh after the first index. Re-index creates a new snapshot. | Editing code inside RepoMind. |
| Code intelligence | Files, symbols, imports, heuristic calls, tests, config links. Python, TypeScript and JavaScript. Optional Tier 2 Tree-sitter grammars, when enabled, get syntax-level indexing with lower confidence. | Compiler-accurate whole-program analysis. |
| Search | Hybrid semantic and keyword search, filters, symbol lookup, one-hop and multi-hop dependency exploration. | Natural-language chat over the repository. |
| Investigation run | Triage, evidence gathering, hypotheses and a root-cause report. | A verified fix guarantee when no reproduction exists. |
| Fix run | For Python repos: reproduction, plan, patch, tests, sandbox execution, verification and report. | Non-Python patch execution in v1. |
| Test execution | Python with Pytest. Base run, patched run and regression run in fresh containers. | JavaScript, TypeScript, Go, Java, Rust execution. |
| Outputs | Structured report, unified diff, test evidence, logs, downloadable artifacts, Markdown summary. | Remote push, pull request, merge, deploy. |
| Collaboration | Organizations, projects, roles, run history, feedback. | Real-time multi-user editing or comments. |
| Operations | Docker Compose deployment, audit log, usage records, metrics, traces, logs, backups. | Multi-region active-active deployment. |

### 5.2 Supported environments

- Server: Linux with Docker Engine. A single host is enough for evaluation.
  Production uses separate control-plane and sandbox-runner hosts.
- Browsers: current and previous major versions of Chromium, Firefox and Safari.
- Git sources: any HTTPS Git endpoint. GitHub and GitLab are common cases, not
  special dependencies.
- Models: local open-weight models through an OpenAI-compatible endpoint
  (vLLM or Ollama). Optional hosted endpoints use the same interface.

### 5.3 Non-goals

RepoMind is not a general chat assistant, an autonomous deployment system, a
static analyzer that proves absence of all bugs, or a replacement for human code
review. It does not train foundation models. It does not fetch or run
production telemetry in v1. It does not guarantee that a `verified` result has
no remaining defect; it guarantees only the recorded checks passed under the
stated limits.

## 6. Key user journeys

### J1. Connect and index a repository

1. An administrator or maintainer creates a project.
2. The user adds an HTTPS repository URL and, for a private repository, selects
   a stored access token.
3. RepoMind validates the URL, fetches the repository into a staging area,
   scans for secrets and builds a snapshot.
4. The UI shows indexing stages and progress. When the snapshot is ready, the
   user sees languages, file counts, skipped files and test frameworks found.
5. If indexing fails, the UI states the failing stage, a safe error message and
   the next action. Partial indexes are never marked ready.

### J2. Understand code before a run

1. The user searches by concept, error text, identifier or file path.
2. Results show the file, symbol, line range, match reason and a short excerpt.
3. The user opens a symbol or file graph to follow imports, calls, inheritance
   and tests. Each edge shows its type, source and confidence.
4. The user can start a run from a file, symbol or search result. The selection
   becomes optional seed context for the run.

### J3. Investigate a bug

1. The user enters a title and problem statement, with optional reproduction
   steps, logs, constraints and acceptance notes.
2. RepoMind pins the latest ready snapshot, or the snapshot the user chose.
3. The run collects evidence, states hypotheses, tests them against code and
   available tests, and returns a root-cause report.
4. Each finding cites evidence. Unsupported hypotheses are marked rejected.
5. The run ends as `investigation_complete`, `needs_info`, `failed` or
   `cancelled`. It does not present a guess as a confirmed cause.

### J4. Propose and verify a fix

1. The user starts a fix run on a Python repository that has runnable tests, or
   lets RepoMind generate a reproduction test.
2. RepoMind must observe a behavioral failure on the base snapshot before it
   treats the bug as reproduced. Environment or dependency errors do not count
   as reproduction.
3. The run plans a small repair, writes a patch, writes or selects regression
   tests, and executes both in fresh sandboxes.
4. A deterministic policy engine checks all mandatory criteria and sets the
   outcome. The Verifier agent explains results but cannot change the label.
5. The user reviews the report, evidence, diff, test outcomes and residual
   risks. The user can download the patch or copy the report.

### J5. Operate and control

1. An administrator sets model endpoints, budgets, concurrency limits, network
   policy and retention.
2. The administrator can see usage by organization, project and run: tokens,
   sandbox seconds, model latency and estimated cost when prices are configured.
3. An operator sees queues, worker health, sandbox runner health and alerts.
4. A security reviewer can read an append-only audit log of who connected what,
   who started or cancelled runs, who approved risky steps and what data left
   the deployment.

## 7. Functional overview

| Area | Summary | Requirement group |
| --- | --- | --- |
| Identity and access | Organizations, users, OIDC or local sign-in, roles, API keys. | FR-AUTH |
| Projects and repositories | Projects, repository connections, credentials, sync. | FR-REPO |
| Snapshots and ingestion | Immutable snapshots, staged ingestion, limits, incremental refresh. | FR-INGEST |
| Code intelligence | Parsing, symbols, dependency edges, test mapping, secret removal. | FR-INDEX |
| Retrieval | Hybrid search, filters, graph exploration. | FR-SEARCH |
| Runs | Create, cancel, list, inspect and reproduce runs; budgets; pinning. | FR-RUN |
| Agents | Evidence-based investigation, planning, patch and test creation, critique. | FR-AGENT |
| Verification | Sandboxed base and patched execution; deterministic outcome labels. | FR-VERIFY |
| Memory | Scoped memories with confidence, provenance, expiry and deletion. | FR-MEM |
| Review output | Report, diff, evidence, logs and artifacts. | FR-OUTPUT |
| Operations | Usage, audit, retention, health, evaluation hooks. | FR-OPS |

Detailed requirements are in [02 Requirements](02-requirements.md).

## 8. Product rules

These rules are mandatory behavior for every implementation milestone.

| Rule | Statement |
| --- | --- |
| PR-1 | Never show `verified` unless the verification policy engine computed it from passing checks. |
| PR-2 | A failing run must explain what failed, what was tried and what the user can do next. |
| PR-3 | A claim about code must cite a file and line range, symbol, test result or log artifact. |
| PR-4 | Repositories, issues, logs, comments and model output are untrusted data. They cannot change tool permissions or policy. |
| PR-5 | A tool-using agent can call only registered tools with validated arguments. It cannot get a free-form shell. |
| PR-6 | Test execution runs with network disabled by default. Any dependency download is a separate, audited, approved step. |
| PR-7 | A patch cannot edit the test harness, sandbox policy, evaluation code or protected test files without a blocking review path and explicit rule check. |
| PR-8 | Secrets found during ingestion are not stored in the index, logs, events, prompts or reports. |
| PR-9 | v1 never pushes, opens a pull request or merges. |
| PR-10 | Deleting a project or organization removes or schedules removal of its data as defined by the retention policy. |
| PR-11 | Model and prompt versions used by a run are recorded for audit. |
| PR-12 | A run never changes the snapshot it pinned. Re-running creates a new run. |

## 9. Success metrics

These are beta targets, not measured results. The evaluation method is in
[14 Testing and Evaluation](14-testing-and-evaluation.md).

| Category | Metric | Beta target |
| --- | --- | --- |
| North star | Accepted verified repairs per 10 fix runs | Establish baseline in M5; improve each release |
| Task quality | True resolved rate on eligible benchmark tasks: the final patch passes independent hidden tests | At least 30% at beta; tasks must have a reproducible failure and runnable tests |
| Trust | False-verified rate, from human audit and hidden tests | Below 2% of runs labeled `verified`; no known false `verified` in the release audit sample |
| Trust | Verified runs with complete evidence and reproducible test artifacts | 100% by policy check |
| Retrieval | Recall@10 for gold files or symbols on the curated retrieval set | At least 0.80 at beta |
| Investigation | Human-rated root-cause correctness for `investigation_complete` runs | At least 60% on the curated set |
| Test quality | Generated reproduction tests that fail on base and pass on patch | At least 90% of generated reproduction tests that reach verification |
| Time | Time from run start to terminal result, median | 15 minutes or less for fix runs on the reference profile |
| Speed | Time to first useful evidence | 90 seconds or less, median |
| Cost | Model and sandbox cost per verified repair | Reported from M5; no mandatory paid API cost |
| Safety | Critical sandbox escapes in the adversarial suite | Zero at every release gate |
| Privacy | Runs that send code to a hosted model when it is disabled | Zero by automated test |
| Reliability | API error rate under the reference load test | Below 1% |
| Accessibility | Core user journeys that meet WCAG 2.2 AA checks | 100% of audited journeys |

A verified label that later fails a hidden test is a product defect with high
priority. It is not treated as an acceptable cost of autonomy.

## 10. Assumptions and dependencies

| ID | Assumption | If false |
| --- | --- | --- |
| A-1 | Users can provide a Linux host with Docker and enough disk for repositories, indexes and sandboxes. | The product cannot run on that host. A managed deployment is not part of v1. |
| A-2 | Python repositories have a declared dependency set and tests that can run offline once dependencies are cached. | Verification may end as `cannot_reproduce`, `needs_info` or `partially_verified`. |
| A-3 | At least one local model endpoint is available for reasoning and embeddings, or an administrator opts into a hosted endpoint. | Runs and semantic search fail with a clear configuration error; lexical search still works. |
| A-4 | Repositories are treated as untrusted. Runner hosts are dedicated to sandbox work. | Shared-kernel container isolation is not sufficient for hostile code. |
| A-5 | Public model context limits and local GPU memory bound the size of one reasoning step. | More retrieval compression and larger budgets are needed; quality may drop. |
| A-6 | Git history is available only if the clone keeps it. RepoMind v1 does not rely on blame for correctness. | Blame-based evidence is best-effort and never the only support for a verified fix. |

## 11. Constraints and product risks

- **Verification is only as good as the tests.** A wrong patch can pass weak or
  missing tests. RepoMind mitigates this with fail-to-pass tests, regression
  checks, critic review and honest `verified` rules. It cannot remove this risk.
- **Local models may be weaker than hosted models.** The default private setup
  can resolve fewer tasks. Model choice is an administrator decision.
- **Repository environments vary.** Native system libraries, private packages
  and external services can prevent offline tests. Such runs must report the
  blocker, not guess.
- **Large monorepos exceed one-index assumptions.** v1 targets repositories up
  to the documented size limits. Larger repositories need partitioned indexing,
  which is a later milestone.
- **Autonomy raises blast-radius risk.** The run graph is bounded, the sandbox
  has no default network and nothing is pushed. These controls reduce risk;
  they do not make hostile code safe on a shared kernel.

Full analysis: [19 Risks, Limits and Trade-offs](19-risks-limitations-tradeoffs.md).

## 12. Release criteria for v1

v1 is ready for self-hosted beta only when all of these are true:

1. All Must requirements for M1 through M6 in [18 Milestones](18-milestones-and-acceptance.md)
   have passed their acceptance checks.
2. The Python fix loop completes on the curated acceptance set with zero
   policy violations of the `verified` label.
3. The sandbox adversarial suite passes with no critical escape or data leak.
4. A clean install on the reference Linux host can connect a repository, index
   it, run an investigation, produce a verified fix on the acceptance task,
   export the report and restore from backup.
5. Known limitations and unsupported cases are documented in the user guide.
