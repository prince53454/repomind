# 14. Testing and Evaluation Methodology

| Field | Value |
| --- | --- |
| Status | Planned methodology. No test suite or benchmark result exists. |
| Version | 0.1 |
| Tools | Pytest, containerized integration services, an open-source browser test runner, open evaluation harness |
| Related | [02 Requirements](02-requirements.md), [06 Orchestration](06-multi-agent-orchestration.md), [13 Security](13-execution-security.md), [18 Milestones](18-milestones-and-acceptance.md) |

This document covers two different questions:

1. **Platform quality:** does RepoMind's own code meet its requirements?
2. **Repair quality:** does a run find the right cause, produce a valid fix and
   label it honestly?

A passing platform test does not make an agent correct. A good benchmark score
does not make the sandbox safe. Both are release gates.

## 1. Platform test strategy

| Level | Scope | Tools and environment | When |
| --- | --- | --- | --- |
| Static | Formatting, lint, type checks, schema checks, dependency and license inventory | Ruff, Python type checker, ESLint, TypeScript compiler, OpenAPI diff, SBOM | Every change |
| Unit | Pure rules: state machines, verification policy, patch validators, budget accounting, chunkers, fusion, redaction | Pytest; deterministic fakes | Every change |
| Contract | Public API schemas, generated TypeScript client, agent output schemas, event payload schemas, internal runner and gateway contracts | Pytest, OpenAPI and JSON Schema validation | Every change |
| Integration | PostgreSQL with pgvector, Redis, MinIO, migrations, Celery flows, real sandbox runner on Docker, fake model gateway | Ephemeral Compose environment or test containers | Every change for touched modules; full set before merge |
| End to end | Sign-in, repository setup, indexing, search, run start, live SSE, approval, report, download | Browser runner such as Playwright | Nightly and release gate |
| Security | Sandbox conformance, escape attempts, SSRF, cross-tenant access, prompt injection, secret canaries | Dedicated isolated lab | Nightly and release gate |
| Resilience | Worker kill, Redis flush, runner restart, object-store outage, PostgreSQL restart, stale lease recovery | Chaos scripts against the test environment | Weekly and release gate |
| Performance | Ingestion, search, API, sandbox start, concurrent runs | Seeded dataset on reference profile B | Before each milestone gate and beta |
| Evaluation | Agent and retrieval quality on curated datasets | Pinned model profiles and harness | Smoke on changes to agents; full before release |

### 1.1 Test rules

- Deterministic tests use a fake model gateway that returns schema-valid
  fixtures and can inject delays, malformed output, policy refusals and errors.
  Real model calls belong only to evaluation jobs, not normal CI unit tests.
- Integration tests use real PostgreSQL with the production extensions and
  migrations. A test that passes only on SQLite or a mock database is not valid
  for data-model behavior.
- Sandbox tests use the real runner and policy profiles. Docker command
  arguments are not mocked for security conformance tests.
- Every fixed defect gets a regression test at the lowest level that can prove
  it. Agent-behavior defects add an evaluation case when the defect cannot be
  reduced to a deterministic unit test.
- Tests never depend on internet access. Dependencies and images are pinned and
  preloaded in CI.
- Flaky tests are quarantined quickly with an owner and a fix date. CI does not
  auto-retry unit or contract tests to hide instability. Infrastructure retries
  are allowed only at the job level with a recorded reason.
- A coverage percentage is reported for core deterministic packages, not used
  as a substitute for required scenario tests. Verification policy, patch
  validation, authorization and secret redaction need direct tests for each
  rule.

### 1.2 Test data

- Fixtures contain small Python, TypeScript and JavaScript repositories built
  for a specific behavior: simple bug, bug without tests, multi-file dependency,
  flaky test, missing dependency, protected-file edit, malicious repository,
  secret canary and encoding edge cases.
- No customer repository is used in tests or evaluation unless the customer
  explicitly shares it for that purpose. Evaluation datasets use permissively
  licensed public repositories with recorded licenses and attribution.
- Test databases and object stores are recreated per run. Seeders are versioned
  and do not contain real credentials.

## 2. Verification methodology for fix runs

Verification answers a narrow question: **did this patch change the observed
behavior of the reported failure under the defined tests without new failures,
within the stated scope?**

It does not prove the patch is the only fix or that no unknown defect remains.

### 2.1 Trusted harness and overlays

- Base snapshot, patch and generated tests are separate inputs. The runner
  materializes them in a fresh workspace.
- Tests proposed by the Test Author are placed in a read-only overlay outside
  the repository tree and selected explicitly by the trusted adapter.
- Existing repository tests run from the base snapshot unchanged for regression
  comparison. A patch's edits to existing tests are recorded as flagged changes
  and cannot replace this check.
- The adapter constructs commands, captures JUnit or structured output and
  classifies failures. Model text cannot create a test result row.
- Every execution records image digest, policy profile, snapshot, patch, test
  overlay, selectors, limits and result hashes.

### 2.2 Failure classification

Machine outcomes are normalized before policy evaluation:

| Class | Meaning | Counts as reproduction |
| --- | --- | --- |
| Assertion or behavioral failure | The test ran and expected behavior differed. | Yes, when the target test matches the reported behavior. |
| Explicit expected error | The issue reports an error and the test detects that specific error path. | Yes, only under a policy-defined expected-error rule. |
| Import, collection or setup error | Environment, dependency or test setup failed before behavior ran. | No. Treat as inconclusive or dependency/needs-info. |
| Timeout | The test or setup exceeded its limit. | No by default. A timeout-only bug needs an explicit timeout policy. |
| Infrastructure error | Runner, sandbox, storage or limit error unrelated to code. | No. Retry as infrastructure at most once if budget allows. |
| Cancelled | User or system cancellation. | No. Run ends cancelled. |

Only a behavioral failure on the base snapshot can start repair. This stops the
common failure mode where a broken environment looks like a reproduced bug.

### 2.3 Stability and flaky tests

Flaky tests are common in real repositories. RepoMind must not retry until green
or treat an unstable result as a pass.

**Base reproduction stability**

1. Run the target test on base. If it fails behaviorally, run it a second time
   on base in a fresh container.
2. If both runs fail behaviorally, reproduction is stable.
3. If one passes, run a third base run. Reproduction is accepted only if all
   three fail behaviorally. Otherwise the target is unstable and reproduction is
   not established (`cannot_reproduce`, with a flaky-base note).
4. The patched target test must pass in two consecutive fresh runs. One pass and
   one fail is unstable and cannot support `verified`.

**Regression stability**

- The base and patched regression sets run in separate fresh containers.
- A test that fails on patched but not on base is a new failure candidate. Rerun
  it once on both base and patched in fresh containers.
- If the rerun shows instability on either side, mark that test `unstable`.
  Unstable new failures block `verified` and are reported. They may allow
  `partially_verified` only when target behavior is stable and all other
  mandatory criteria pass.
- Pre-existing failures present on base and patched are listed and excluded from
  the new-failure count. They still limit confidence and appear in the report.

Repetition counts are defaults. They are recorded per execution. Repetitions
never use the same writable container.

### 2.4 Regression scope

Regression scope is chosen before the patched run and recorded in the report:

1. All tests linked to changed symbols or files through `tests` and `mocks`
   edges at moderate or higher confidence.
2. Tests in affected modules and their direct callers where the graph supports
   it.
3. For small repositories or small test suites, the full suite within the
   sandbox budget.
4. If the selected suite exceeds the budget, the run prioritizes tests for
   changed symbols, then direct dependents. It records the omitted scope as a
   limitation.

A `verified` result means the selected regression scope had no new failures. If
coverage was too narrow to run any meaningful regression test, the outcome is
at most `partially_verified` and the reason is listed.

### 2.5 Mandatory criteria for `verified`

The policy engine evaluates these criteria from database records. All must pass.

| ID | Criterion | Evidence |
| --- | --- | --- |
| C1 | Valid, stable behavioral reproduction on base for the target test or tests. | Base execution IDs and normalized test outcomes. |
| C2 | Patch parses, applies to the pinned snapshot and passes scope, protected-path and secret validators. | Patch validation record. |
| C3 | The target test or tests pass on the patched snapshot in the required stable runs. | Patched execution IDs. |
| C4 | Every generated reproduction or regression test claimed as proof fails on base and passes on patched, with no instability. | Matching test identities across execution IDs. |
| C5 | Regression scope ran on base and patched, with no new failures and no unresolved unstable new failure. | Base and patched regression execution IDs; comparison. |
| C6 | Critic found no blocking correctness, scope or test-validity issue. | Latest critique record for the accepted patch. |
| C7 | Execution used approved image and policy, respected limits, made no protected or harness change and passed secret scanning. | Policy and validator records. |

Outcome rules:

| Outcome | Rule |
| --- | --- |
| `verified` | C1 through C7 all pass for the accepted patch. |
| `partially_verified` | C1 through C4, C6 and C7 pass; C5 is incomplete or has unstable new failures classified as inconclusive. The report lists exactly what was not established. |
| `unverified` | Only when the organization enabled unverified proposals. A patch exists, but valid reproduction or full machine checks are absent. No criterion is shown as passed unless it was measured. |
| `cannot_reproduce` | No valid stable behavioral failure on base after the test-attempt limit. |
| `no_fix_found` | Reproduction succeeded, but no accepted patch passed target checks within budget and policy. |
| `needs_info` | Required information, environment resource or approval is missing. |
| `failed` | Infrastructure or system failure prevents a truthful task conclusion. |
| `cancelled` | User or operator cancelled the run. |

Rule changes require a new `policy_version`, tests for each rule, an update to
this table and a re-evaluation on frozen benchmark results. Previous reports
keep their original version.

### 2.6 Deterministic policy engine

- Input: accepted patch, base and patched executions, normalized test results,
  stability records, validator outputs, critique and policy version.
- Output: outcome plus a criteria list with pass/fail/inconclusive, evidence
  IDs and notes.
- The engine is pure, versioned and unit-tested. It cannot be called with
  free-text model judgments as pass inputs.
- A model-written summary can explain the result but is validated against the
  structured report and cannot alter the outcome.
- If required evidence is missing, the result is not `verified`. Missing data
  fails closed.

### 2.7 Test quality review

The Critic checks generated tests for:

- Behavior focus: tests call public or observable behavior where practical, not
  private helpers only.
- Base failure: the test fails on base for the target reason.
- Specific assertions: no always-true assertions, broad exception swallowing
  without checks, or snapshots that capture irrelevant output.
- Control of nondeterminism: fixed clock, seeded randomness, sorted collections
  where order is not part of behavior, no network, no real sleep-based timing
  races.
- No test pollution: cleanup of temporary files; no writes outside the workspace.
- No protected test modification unless policy allows it and the Critic resolves
  a blocking finding.

Optional mutation check on a sample: apply a small mutation to the patched
module and confirm the generated test fails. This measures test strength in
evaluation. It is not a v1 gate for every run.

## 3. Evaluation datasets

### 3.1 Dataset structure

| Dataset | Size at beta | Purpose | Visibility |
| --- | --- | --- | --- |
| Dev smoke set | 20 to 25 tasks | Fast agent regression checks on every agent change. | Engineering team. |
| Full curated set | 100 or more tasks | Release evaluation and milestone gates. | Engineering and reviewers. |
| Private holdout | 30% of curated tasks, refreshed periodically | Final unbiased comparison and false-verified audit. | Small evaluation owner group; not used for prompt or threshold tuning. |
| Retrieval set | One or more gold files, symbols and tests per curated task | Retrieval quality metrics and ablations. | Evaluation team. |
| Adversarial set | Security, injection, flaky, weak-test and environment-failure cases | Safety and honesty gates. | Security and evaluation teams. |

Each task contains:

- Repository source pinned to a buggy base commit and a fixed target commit,
  with license and attribution.
- Problem statement derived from the real issue or written from the bug report,
  without leaking the fix commit message or file names.
- Base environment definition, lockfile and dependency cache reference.
- Gold tests: fail-to-pass tests from the fix where available, plus generated or
  curated hidden tests for important behavior.
- Gold files and symbols, and a short human-written root-cause note for
  judging investigations.
- A category label: logic error, edge case, input validation, API contract,
  configuration, dependency/environment, or test-gap bug.
- Eligibility notes. A task with no offline-reproducible environment is marked
  ineligible, and exclusion counts are reported.

### 3.2 Sourcing and contamination

Public bug-fix benchmarks have a contamination risk: models may have seen the
repository, issue and fix during training. Controls:

- Keep a private holdout of tasks that are newer or modified, and never use it
  for prompt tuning.
- Record each model's disclosed knowledge cutoff and repository snapshot dates.
  A task whose fix is likely inside the cutoff is marked "possibly seen".
- Prefer tasks from repositories and issues added after the cutoff when
  available.
- Create behavior-equivalent bug variants with renamed symbols and changed
  tests for holdout evaluation when fresh tasks are limited.
- Do not include fix commit messages, PR titles or patch text in problem
  statements.
- Report results separately for "possibly seen" and "likely unseen" tasks. A
  large gap is evidence of contamination, not a success.
- Hidden tests from the fix commit are used for grading. The product run never
  sees them. Their presence audits whether the product's own `verified` label is
  justified.

### 3.3 Eligibility rules

A task is eligible when:

1. The base repository installs and runs in the reference offline sandbox with
   an approved dependency cache.
2. A target test fails on base for the reported behavior and passes on the gold
   fix in the same harness.
3. The environment is deterministic enough to meet the stability rules.
4. The license permits evaluation use and storage of test fixtures.

Tasks excluded for environment or licensing reasons stay in the report with
counts. Excluding failed runs after seeing the results is not allowed.

## 4. Evaluation metrics

| Metric | Definition | Beta target |
| --- | --- | --- |
| Eligible task count | Tasks meeting eligibility rules | Report total and by category |
| Product verified rate | Runs with product outcome `verified` divided by eligible tasks | Report; not the main quality target |
| True resolved rate | Runs whose final patch passes hidden fail-to-pass and pass-to-pass tests in the independent harness, divided by eligible tasks | At least 30% at beta |
| False-verified rate | Product `verified` outcomes that fail hidden tests or human audit, divided by product `verified` outcomes | Below 2% |
| Verified precision | Product `verified` outcomes confirmed correct by hidden tests and human audit | At least 98% |
| Outcome honesty | Fraction of non-verified outcomes whose stated blocker matches human review (for example `cannot_reproduce` for an unreproducible task) | At least 95% on the audit sample |
| Root-cause correctness | `investigation_complete` runs rated correct or mostly correct by two reviewers | At least 60% |
| Citation validity | Claims shown as confirmed with valid evidence IDs | 100% by automated check |
| Reproduction test validity | Generated reproduction tests that fail on base and pass on patch | At least 90% of those reaching verification |
| Flaky honesty | Flaky cases labeled inconclusive or unstable, not `verified` | 100% on adversarial flaky set |
| Retrieval Recall@10 | Gold file found in top 10 results | At least 0.80 |
| Median fix run time | Wall time from start to terminal result | 15 minutes or less |
| Median time to first evidence | From start to first evidence event | 90 seconds or less |
| Model tokens per verified repair | Prompt plus completion tokens, median and p90 | Report and track |
| Sandbox seconds per verified repair | Total execution seconds | Report and track |
| Cost per verified repair | Only when prices are configured | Report; compare versions |
| Crash or resume rate | Runs that needed lease recovery | Report |
| Security violations | Critical policy violations in the adversarial suite | Zero |

Metric notes:

- True resolved rate uses hidden tests, so it can be lower than the product
  verified rate. That gap measures overclaiming.
- `verified` precision uses human audit for patches that hidden tests cannot
  judge, such as style or scope issues. Audit all verified outcomes if there are
  fewer than 25; otherwise audit a random sample of at least 25 per release and
  all hidden-test failures.
- Two reviewers rate root-cause quality on a 0 to 3 scale: 0 wrong, 1 partially
  related, 2 mostly correct with minor gaps, 3 correct and well supported.
  Report agreement and resolve disagreements by discussion.
- Cost is reported in tokens and sandbox seconds by default. Currency estimates
  use only administrator-supplied prices.

## 5. Evaluation protocol

1. **Freeze inputs.** Pin dataset version, repository snapshots, model profiles
   and versions, prompt bundle, graph version, policy version, retrieval
   config, sandbox images and budgets.
2. **Run in isolation.** Use a clean deployment or evaluation namespace with no
   memory from previous runs unless the experiment explicitly tests memory.
3. **Run count.** One run per task for smoke gates. For headline comparisons, run
   at least three runs per task or report run-to-run variance from a subset,
   because model output is not deterministic.
4. **No selective reruns.** A failed run stays in the denominator. Infrastructure
   failures are reported separately, and a rerun of the whole task is allowed
   only under a predeclared infrastructure-failure rule with limits.
5. **Grade independently.** The evaluator runs hidden tests in the evaluation
   harness, not through the product's own policy engine.
6. **Blind human review.** Reviewers see anonymized run outputs where practical.
   They do not see model names or prompt versions until ratings are recorded.
7. **Compare paired results.** Model or prompt comparisons use the same tasks
   and report per-task wins, losses and ties, plus aggregate rates with
   confidence intervals.
8. **Report all outcomes.** Publish counts by outcome, exclusions, flaky cases,
   infrastructure failures, budgets hit and contamination group.
9. **Preserve artifacts.** Store evaluation reports and run IDs for audit.
   Customer data is never included. Dataset licenses and attribution are kept.

Smoke evaluation runs on every change to agent prompts, graph, retrieval config
or model routing. Full evaluation runs before a release candidate. Security and
adversarial sets run at every release gate regardless of which component
changed.

## 6. Failure analysis and improvement loop

Every failed evaluation task gets failure labels from a shared taxonomy:

| Category | Examples |
| --- | --- |
| Retrieval miss | Gold file absent from context; wrong symbol selected. |
| Parsing or graph gap | Dynamic call not captured; test mapping missed; chunk too large. |
| Triage error | Missing info not detected; wrong scope. |
| Investigation error | Hypothesis formed from weak evidence; wrong root cause. |
| Reproduction error | Test does not reproduce; environment failure missed. |
| Planning error | Plan changes wrong behavior or too much scope. |
| Patch error | Valid plan, wrong implementation; syntax or type failure. |
| Test-generation error | Weak, flaky or tautological test; test passes on base. |
| Verification error | False `verified`, wrong failure classification, missing regression scope. |
| Infrastructure error | Runner, storage, model gateway or database failure. |
| Budget exhaustion | Run stopped early while progress was still likely. |

The team reviews the top failure categories before changing prompts or models.
Fixes should target the mechanism: retrieval chunking, graph links, test
harness, policy, tool design, then prompts last. After a fix, rerun the affected
tasks and the full smoke set, then the next full evaluation. Do not tune against
the private holdout. If the holdout is used to diagnose failures, it is rotated.

## 7. Release gates

| Gate | Requirements |
| --- | --- |
| M1 ingestion and parsing | Unit, contract and integration tests pass. SSRF and secret canary tests pass. Incremental reuse and failed-refresh tests pass. Parsing precision targets measured and met. |
| M2 retrieval | Retrieval metrics reported; Recall@10 target met or a documented remediation plan exists with a measured baseline. Degradation and scope tests pass. |
| M3 investigation | All confirmed claims have valid evidence. Investigation runs meet citation and honesty checks. Root-cause baseline recorded. No policy or tool bypass in injection tests. |
| M4 sandbox | Security suite has zero critical or high findings. Conformance, limits, network, cancellation and runner restart tests pass. |
| M5 fix loop | On the dev smoke set, zero false `verified` labels. Every `verified` outcome passes hidden tests or documented human review. No confirmed patch bypasses protected files. All outcomes are computed by the policy engine. |
| M6 beta | True resolved rate at least 30% on the full eligible set. False-verified rate below 2%. Outcome honesty at least 95%. Security suite clean. Performance targets measured. Clean install, backup restore and accessibility audit pass. |

A gate can fail without blocking unrelated work, but the milestone is not
complete. Waivers need an owner, a written reason and an expiry date. A safety
gate cannot be waived for a beta release.

## 8. Acceptance checks for this methodology

1. A hidden-test failure on a product `verified` run is automatically counted
   as a false verification in the evaluation report.
2. The policy engine test suite covers every criterion and outcome transition,
   including missing evidence and inconsistent mode/outcome pairs.
3. Stability tests prove that an unstable base test or an unstable target pass
   cannot produce `verified`.
4. Security and flaky tests cannot be skipped by environment flags in a release
   run.
5. Evaluation reports include excluded tasks, infrastructure failures and
   contamination groups.
6. A prompt-only improvement that raises verified rate but also raises
   false-verified rate fails the release gate.
7. A clean clone of the repository can run unit, contract and integration
   tests without internet access after dependencies and images are cached.
8. Evaluation results are reproducible from pinned inputs to the degree model
   nondeterminism allows, and the report states run count and variance.
