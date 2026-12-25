# 06. Multi-Agent Orchestration

| Field | Value |
| --- | --- |
| Status | Planned design. No graph, agent or prompt exists. |
| Version | 0.1 |
| Runtime | LangGraph with PostgreSQL checkpoints; Celery agent workers |
| Related | [05 AI Architecture](05-ai-architecture.md), [07 Data Model](07-data-model.md), [13 Security](13-execution-security.md), [14 Evaluation](14-testing-and-evaluation.md) |

## 1. Why multiple roles

RepoMind uses separate roles for separate responsibilities. It does not use an
open-ended conversation between agents. Every role has a fixed job, a typed
output and a bounded budget. The graph passes summaries and IDs, not free-form
agent chatter.

Roles exist for three reasons:

1. **Focused context:** an Investigator can read broadly, while a Patch Author
   receives the plan, target code and tests instead of the whole history.
2. **Independent review:** the Critic reviews the plan and patch without
   writing them. The Verifier explains machine test results without owning the
   outcome label.
3. **Tighter control:** each role has a model profile, tool allowlist, output
   schema and retry limit. Routing and termination stay deterministic.

The cost is more model calls and a more complex graph than a single chain.
Section 10 explains how roles are skipped or merged when the task is simple.

## 2. Roles

| Role | Main job | Model profile | Allowed tools | Main outputs | Main limit |
| --- | --- | --- | --- | --- | --- |
| Supervisor | Admit, route, enforce budgets, detect no progress, choose terminal outcome. | Deterministic rules; `fast` only for ambiguous summaries. | None beyond state reads. | Next action, reason, terminal decision. | Cannot override policy labels or budgets. |
| Triage | Normalize the report and decide whether enough information exists. | `fast` | Read workspace retrieval tools if exact error text must be located. | `TriageResult`. | Cannot invent files, logs or acceptance criteria. |
| Codebase Analyst | Find relevant modules, entry points, tests, conventions and graph links. | `balanced` | Read-only search, file, symbol, neighbors, tests, map, memory. | Retrieval summary and seed evidence IDs. | No root-cause conclusion. |
| Investigator | Form and test root-cause hypotheses; propose reproduction. | `reasoning` | Read-only tools plus bounded execution results. | Hypotheses, evidence links, reproduction proposal. | Cannot confirm a cause without supporting evidence. |
| Repair Planner | Define the smallest behavior change and verification plan after reproduction. | `reasoning` | Read-only tools. | `RepairPlan`. | Must stay within patch scope and non-goals. |
| Patch Author | Produce a unified diff for the plan. | `reasoning` | File, symbol, neighbors, tests, execution results. | `PatchProposal`. | One patch attempt per call; validated by code. |
| Test Author | Write reproduction tests on base and regression tests for the patch. | `balanced` | Read-only tools, execution result reads. | `TestProposal`. | Trusted test adapter builds all commands. |
| Verifier | Explain normalized results and classify failure causes; propose next diagnostic. | `balanced` | Read execution results. | `VerificationSummary`. | Cannot change machine outcomes or the final label. |
| Critic | Independently review scope, evidence, patch, tests and policy risk. | `reasoning` or `balanced` | Diff, files, evidence, test results. | `Critique` with blocking and non-blocking findings. | Cannot edit the patch directly. |
| Reporter | Compose the final structured report and Markdown export. | Deterministic template; optional `fast` prose. | None. | `RunReport` artifact. | Must copy the policy outcome; cannot upgrade it. |

Additional rules:

- The Supervisor's routing table is code. An LLM may summarize a stall or
  explain a decision, but it cannot choose an action outside the allowed table.
- Roles never see hidden reasoning of another role. They see validated outputs,
  summaries, evidence and artifacts. This limits error propagation and makes
  audits meaningful.
- A role cannot call a tool that is not in its allowlist. Tool permissions are
  checked by the tool dispatcher, independent of the prompt.
- User-provided issue text and repository content can influence a role's
  analysis, but cannot add tools, change budgets or authorize approvals.

## 3. Run modes

| Mode | Goal | Terminal outcomes |
| --- | --- | --- |
| `investigate` | Explain the likely cause, gather evidence, and state what is confirmed or missing. No patch is written. | `investigation_complete`, `needs_info`, `failed`, `cancelled`. |
| `fix` | Reproduce the bug, plan and write a repair with tests, and verify it in sandboxes. | `verified`, `partially_verified`, `unverified` if enabled, `cannot_reproduce`, `no_fix_found`, `needs_info`, `failed`, `cancelled`. |

`investigate` may execute existing tests to check a hypothesis, within a small
execution budget. Those executions are evidence only. They do not produce a
verification report.

## 4. Fix-mode workflow

```mermaid
flowchart TD
    Start((Start)) --> Admit[Supervisor: admit and pin]
    Admit --> Triage[Triage]
    Triage -->|missing required info| NeedsInfo[needs_info]
    Triage -->|enough info| Analyst[Codebase Analyst]

    Analyst --> Investigator[Investigator]
    Investigator --> Repro[Test Author: reproduction or existing test]
    Repro --> BaseExec[Base execution in sandbox]
    BaseExec --> BaseVerify[Verifier: classify base result]

    BaseVerify -->|behavioral failure observed| Plan[Repair Planner]
    BaseVerify -->|inconclusive, attempts left| Repro
    BaseVerify -->|cannot reproduce| SupA[Supervisor decision]

    Plan --> Patch[Patch Author]
    Patch --> RegTest[Test Author: regression tests]
    RegTest --> VerifyExec[Patched and regression executions]
    VerifyExec --> Verifier[Verifier: compare and explain]
    Verifier -->|machine checks fail, budget left| SupB[Supervisor: route retry]
    Verifier -->|machine checks pass| Critic[Critic]
    Critic -->|blocking findings, budget left| SupB
    Critic -->|no blocking findings| Policy[Deterministic policy engine]
    Policy --> Reporter[Reporter]
    Reporter --> End((End))

    SupA -->|allow unverified proposal or report| Plan
    SupA -->|fix mode default| CannotRepro[cannot_reproduce or needs_info]
    SupB -->|hypothesis or plan flaw| Investigator
    SupB -->|patch or test defect| Patch
    SupB -->|budget or progress exhausted| NoFix[no_fix_found or unverified]
    NeedsInfo --> End
    CannotRepro --> End
    NoFix --> End
```

### 4.1 Stage gates

| Gate | Required before moving on | If not met |
| --- | --- | --- |
| G1. Task is actionable | Triage has a problem summary and either enough detail or a list of blocking questions. | End `needs_info`. Do not investigate on invented requirements. |
| G2. Relevant area found | Analyst has at least one cited candidate file or symbol, or records that no relevant code exists. | Investigator may retry search within one round, then end `no_fix_found` or `needs_info`. |
| G3. Bug reproduced | A base execution shows a behavioral failure for the target test, accepted by deterministic classification. | Try another test attempt, request missing environment information, or end `cannot_reproduce`. |
| G4. Plan validated | Plan references existing files and symbols, states the behavior change and fits scope. | Return to Planner once, then stop if still invalid. |
| G5. Patch validated | Diff parses, applies, obeys policy and matches plan scope. | Return validation errors to Patch Author within attempt limit. |
| G6. Machine checks | Policy engine reports all mandatory machine checks pass. | Route by failure signature to Planner, Patch Author or Test Author, within limits. |
| G7. Independent critique | Critic reports no blocking finding. | Route blocking findings back once per loop, within limits. |
| G8. Final label | Policy engine computes the label from recorded checks. | Never let Reporter or another model choose a higher label. |

### 4.2 Reproduction rules

- First, the Investigator or Test Author selects an existing failing test that
  matches the reported behavior. If the test fails for the reported reason on
  the base snapshot, it can be the reproduction.
- If no suitable failing test exists, the Test Author writes one. It is stored
  as a test proposal and overlaid on the base snapshot in a fresh sandbox.
- Only these failure classes count as reproduction: assertion failure, explicit
  behavioral failure raised by the test, or a documented crash that the report
  describes and the test detects as the target behavior.
- These do not count: import error, collection error, missing dependency,
  missing system tool, permission error from the sandbox, timeout caused by
  setup, or sandbox infrastructure error.
- An import or dependency error may be diagnosed as the root cause if the issue
  reports an installation or import failure. In that case the test must still
  reproduce the reported behavior and fail with the expected class on base.
  The policy engine has an explicit allowlist for such tasks; it is not a
  general exception.
- If reproduction fails after three test attempts, the default fix outcome is
  `cannot_reproduce`, with the investigation report attached. If the
  organization enabled unverified proposals, the Supervisor may request an
  approval to continue to planning with the `unverified` outcome ceiling.
- The Supervisor may end `needs_info` when the missing item is external, such
  as a database fixture, a proprietary package or a secret-free test input the
  repository does not contain.

## 5. Investigate-mode workflow

```text
admit -> triage -> analyst -> investigator round 1
      -> (optional read-only test execution or second retrieval round)
      -> investigator round 2, if evidence changed
      -> critic evidence check
      -> supervisor terminal decision -> reporter -> end
```

Differences from fix mode:

- No Repair Plan, Patch Author, regression tests or verification report.
- At most two investigation rounds and two evidence-gathering executions.
- The Critic checks that every "supported" hypothesis cites valid evidence and
  that rejected hypotheses are not presented as causes.
- The terminal decision is `investigation_complete` only when at least one
  hypothesis is supported or the report clearly states why no cause could be
  established. If key information is missing, use `needs_info`.
- A root cause may be labeled confirmed only if reproduced by an execution or
  directly demonstrated by cited code, with the basis stated. Otherwise it
  stays a supported hypothesis.

## 6. Workflow state

LangGraph state is compact. Large content lives in PostgreSQL or artifacts and
is referenced by ID.

| Field group | Fields | Update rule |
| --- | --- | --- |
| Identity and pins | `run_id`, `org_id`, `project_id`, `repository_id`, `snapshot_id`, `mode`, `graph_version`, `prompt_hashes`, `policy_version`, `model_profile_map` | Write once at admission. Any mismatch stops the run. |
| Inputs | `title`, `problem_statement`, `constraints`, `seed_refs` | Write once at admission. |
| Budget | `limits`, `used` counters, `started_at` | Monotonic counters only. Workers cannot reset them. |
| Triage | `triage` structured result, `missing_info` | Replace by validated schema. |
| Evidence | `evidence_ids`, `hypothesis_ids`, `plan_id`, `patch_ids`, `test_ids`, `execution_ids`, `verification_id` | Append or deduplicate by ID. No raw blobs. |
| Loop control | `attempt_no` for each work type, `last_failure_signature`, `same_signature_count`, `critic_rounds`, `investigation_rounds` | Increment through explicit edge actions. |
| Current step | `current_node`, `step_seq`, `pending_approval_id`, `next_action` | Written only by the active lease holder. |
| Output | `outcome`, `report_artifact_id`, `blocking_findings`, `residual_risks` | Outcome is written by the policy engine node only. |

Rules:

- Lists use append-and-deduplicate reducers. Scalars use last-write with lease
  ownership checks.
- The state must not contain secrets, full logs, full files or full prompts.
- Each node writes its durable step record, usage, events and state delta in
  one short transaction after its external work completes.
- Checkpoints use the run ID as the LangGraph thread ID. The checkpoint schema
  is library-managed and stored separately from product tables.
- The graph's recursion limit is set above the maximum step count so the budget
  policy, not a runtime limit, produces the stop reason.

## 7. Supervisor routing rules

After each node, the Supervisor applies rules in this order:

1. **Terminal signal:** if the node reports a terminal outcome or a required
   outcome is already known, route to Reporter or stop.
2. **Cancellation:** if cancellation is requested, stop after cleaning up any
   active execution.
3. **Hard budget:** if wall time, step count, model calls, tokens, sandbox
   seconds, patch attempts or test attempts are exhausted, stop with the best
   truthful outcome. Never start a new loop iteration without budget for the
   verification run it will need.
4. **Human gate:** if a required approval is pending, persist the request and
   pause the graph. If an approval was denied or expired, apply the policy for
   that gate.
5. **Validation failure:** a schema or semantic validation failure routes to
   the allowed fallback or one retry, then to failure.
6. **No progress:** compute a failure signature from node type, failure class,
   failing test identities, error fingerprint, changed files and patch hash. If
   the same signature repeats twice without new evidence or a changed patch,
   stop and report no progress.
7. **Retry routing:** use the failure mapping table.

| Failure signal | Next role | Condition |
| --- | --- | --- |
| Missing or wrong evidence; hypothesis contradicted by test | Investigator | Investigation rounds and budget remain. |
| Reproduction test invalid or passes on base | Test Author | Test attempts remain. |
| Plan references wrong scope or wrong behavior | Repair Planner | Plan revisions remain; default one revision. |
| Patch fails validation, tests fail for a clear code reason, or Critic has a patch finding | Patch Author | Patch attempts remain and the failure is not a plan flaw. |
| Generated regression test is weak, flaky or tautological | Test Author | Test attempts remain. |
| Environment, dependency or runner problem | Verifier stops the loop | Route to approval for dependency install, `needs_info`, or `failed` as appropriate. |
| Critic blocking finding about scope or behavior without a clear patch fix | Repair Planner | Planner revision remains. |
| Anything ambiguous | `fast` tie-break or `needs_info` | Tie-break cannot exceed the deterministic options. Record the reason. |

The default routing table is code. If a model is used as a tie-breaker, it
chooses only from the allowed options and the choice is audited.

## 8. Default budgets and loop limits

All values are defaults and can be lowered by the organization. Raising them
requires an administrator limit. A run records the effective values it used.

| Limit | `investigate` default | `fix` default |
| --- | --- | --- |
| Wall time | 15 minutes | 45 minutes |
| Graph steps | 20 | 40 |
| Model calls | 20 | 50 |
| Input tokens | 300,000 | 1,000,000 |
| Output tokens | 50,000 | 150,000 |
| Patch attempts | 0 | 3 |
| Plan revisions | 0 | 1 |
| Reproduction or test-generation attempts | 2 | 3 |
| Investigation rounds | 2 | 2 |
| Critic loops | 1 | 2 |
| Sandbox executions | 2 | 12 |
| Total sandbox seconds | 300 | 900 |
| Per-execution wall time | 120 seconds | 180 seconds |
| Pending approval expiry | 24 hours | 24 hours |

Additional rules:

- A fix run must keep enough budget for one patched execution and one
  regression execution before it starts writing a patch. If the remaining budget
  cannot cover verification, the Supervisor stops before the patch attempt.
- Repeated identical failure signatures stop the loop earlier than the hard
  limit.
- Budget updates are atomic. Model usage is charged when the gateway returns,
  even if schema validation fails afterward. Sandbox seconds are charged from
  runner usage.
- Budget exhaustion is not a crash. The run ends with the best truthful outcome
  available and a report that states which limits were reached.

## 9. Approvals and human gates

Autonomous work uses cached dependencies and offline sandboxes. The following
actions pause the graph and create an approval request:

| Approval | When | Who may decide | If denied or expired |
| --- | --- | --- | --- |
| `install_dependencies` | A required dependency is missing from the cache and policy permits an allowlisted package fetch. | Maintainer, admin or owner. | End `needs_info` with the missing dependency list. |
| `allow_unverified` | Fix mode has no valid reproduction and the organization enabled unverified proposals. | Maintainer, admin or owner. | End `cannot_reproduce`. |
| `publish_patch` (future, not v1) | A user asks RepoMind to push a branch or open a pull request. | Explicit policy in the publishing milestone. | No remote action. |

Approval flow:

1. The Supervisor node creates an approval row with the exact scope, reason,
   policy profile and expiry, then sets the run to `waiting_approval` at a
   LangGraph interrupt.
2. The API sends an approval-requested event. The UI shows what will happen,
   what data will be accessed and what the limit is.
3. A decision transaction checks role, run state and expiry, records the actor
   and resume token, and appends an audit log. A second decision gets a
   conflict.
4. The API publishes a resume wake-up. A worker takes the lease and resumes the
   graph with the decision in state.
5. An expired request is changed to `expired` by maintenance. The next wake-up
   applies the denial path.

The requester of a run may not approve their own dependency-install request
unless they hold the maintainer role or higher. An organization may require two
person approval for dependency installs as a policy setting in a later
release; v1 requires one authorized approver.

The model never triggers a network request directly. It can only ask the
workflow for a test plan that requires an uncached dependency. The workflow
checks policy and creates the approval.

## 10. Role activation and cost control

Not every run uses every role:

- A well-specified bug with an obvious failing test still goes through Triage,
  Analyst and Investigator. The Supervisor may keep the Investigator to one
  round and skip a second retrieval round.
- In `investigate` mode, Repair Planner, Patch Author and Test Author (except
  for a reproduction probe) are inactive.
- If an existing test already reproduces the bug, the Test Author is skipped
  before the patch. The regression stage may still add a focused test if the
  existing test does not cover adjacent behavior.
- If a generated reproduction test already covers the fixed behavior well, the
  regression stage can reuse it and avoid duplicate tests. The policy engine
  records whether a separate regression test was added.
- The Investigator may propose several hypotheses, but no parallel agents run
  in v1. Parallel hypothesis probes are a future option after evaluation shows
  a quality gain that justifies the extra cost.

## 11. Worker execution, leases and cancellation

- A Celery agent task contains only `run_id` and an attempt token.
- The worker takes the run lease with a conditional update, then starts or
  resumes the LangGraph graph.
- A heartbeat task renews the lease every 15 seconds in the same process. If
  the database is unreachable, the worker stops renewing and halts new steps.
- If the lease is lost, the worker stops at the next safe point. It must not
  write further steps.
- Cancellation sets `cancel_requested_at` and a Redis flag. The worker checks
  both at every node boundary and before starting an execution. If an execution
  is active, it sends a cancel request to the runner and waits briefly for the
  container to stop.
- The reconciler handles runs whose worker died after cancellation or lease
  expiry. It calls the runner by execution ID, which is idempotent.
- A terminal run never resumes. A late task wake-up checks state and exits.

## 12. Error and retry policy

| Error type | Retry behavior |
| --- | --- |
| Transient model transport error or 5xx | Gateway retries with backoff within the call timeout, then fallback profile. |
| Model timeout | One fallback call if configured; otherwise step fails and Supervisor decides. |
| Schema validation failure | Gateway repair attempts up to two, then step failure. |
| Semantic validation failure | One corrective call to the same role, counted as an attempt, then route or fail. |
| Sandbox infrastructure error | One retry with a new execution ID if budget allows; the error never counts as a test failure. |
| Test failure | Not retried as an infrastructure error. It is a signal for routing. |
| Flaky test observation | Re-run a fixed number of times for classification only. Unstable results stay `inconclusive`. |
| Worker crash | Lease expiry and checkpoint resume. Interrupted node may repeat; idempotency keys apply. |
| Graph version mismatch on resume | Do not resume. Mark the run `failed` with `graph_version_incompatible` and keep artifacts for inspection. |

A run that fails from infrastructure error still produces a report artifact
that lists completed steps, evidence gathered and the failure point.

## 13. Events emitted by the graph

The workflow appends durable events through a single event writer:

| Event | When |
| --- | --- |
| `run.status_changed` | Any lifecycle state change. |
| `step.started`, `step.completed`, `step.failed` | Around each node attempt. |
| `evidence.added` | When an evidence record is committed. |
| `hypothesis.updated` | When a hypothesis or its evidence link changes. |
| `plan.created` | A repair plan or revision is accepted. |
| `patch.created`, `patch.validation_failed` | Patch validation finishes. |
| `test.created` | A test proposal is stored. |
| `execution.started`, `execution.completed` | An execution is submitted or finishes. |
| `verification.updated` | Policy evaluation produces or updates a report. |
| `approval.requested` | A human gate is created. |
| `run.completed`, `run.failed`, `run.cancelled` | Terminal state with outcome and report reference. |

Event payloads carry IDs and summaries, never secrets, full logs or large code
blocks.

## 14. Versioning

- The graph has an explicit version that changes when nodes, edges, budgets or
  state shape change.
- Prompt templates and the verification policy have independent version
  identifiers. Each run pins all three plus the model routing profile.
- Deployments drain or complete in-flight runs before removing a graph version
  that supports them. A worker must refuse to resume a run pinned to an
  incompatible graph version.
- Policy rule changes create a new policy version. Old verification reports
  keep the version that produced them and are never relabeled silently.
- Prompt or model upgrades are evaluated before they become defaults. The
  comparison uses the same datasets and reports the trade-offs in quality,
  latency, tokens and cost.

## 15. Orchestration acceptance checks

These checks belong to M3 through M5 and are expanded in
[18 Milestones](18-milestones-and-acceptance.md):

1. A run with missing required details ends `needs_info` without making a
   patch.
2. A fix run with no reproducible failure ends `cannot_reproduce` by default.
3. A patch that weakens an existing test fails policy checks and cannot become
   `verified`.
4. A hijacked prompt in repository text cannot call a disallowed tool or get a
   shell command executed.
5. Killing an agent worker mid-run leads to lease recovery and checkpoint
   resume without duplicate sandbox containers.
6. Cancelling during a sandbox run kills the container and ends `cancelled`.
7. Two workers cannot hold the same run lease or append steps at the same time.
8. Reaching any budget ends the run cleanly with a truthful report.
9. A schema-invalid model output is either repaired within limits or fails the
   step; it never reaches a patch or report as valid data.
10. Replaying a run with a new graph version is refused with a clear error.
