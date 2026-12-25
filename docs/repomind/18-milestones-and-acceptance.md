# 18. Development Milestones and Acceptance Criteria

| Field | Value |
| --- | --- |
| Status | Planned roadmap. No milestone is started or complete. |
| Version | 0.1 |
| Sequence | M0 through M6 are v1 gates. M7 is post-v1. |
| Related | [02 Requirements](02-requirements.md), [14 Testing and Evaluation](14-testing-and-evaluation.md), [19 Risks](19-risks-limitations-tradeoffs.md) |

## 1. Delivery approach

Each milestone ships a thin vertical slice that can be demonstrated on a clean
deployment. A milestone is complete only when its exit criteria pass with
evidence: test reports, benchmark reports, security results, traces and a
recorded demo. Code merged before a gate is still unfinished work until the gate
passes.

The size labels are relative, not calendar promises. Durations depend on team
size, local model quality and how much evaluation data is ready. M1 and M4 are
the highest-uncertainty milestones. A calendar plan is created after M1
measurements.

| Milestone | Name | Relative size | Depends on | Main requirement groups |
| --- | --- | --- | --- | --- |
| M0 | Specification and engineering skeleton | S | None | NFR-MAINT, NFR-SEC baseline |
| M1 | Ingestion, snapshots and code intelligence | L | M0 | FR-AUTH, FR-REPO, FR-INGEST, FR-INDEX, FR-OPS-1/2/4 |
| M2 | Hybrid retrieval and code explorer | M | M1 | FR-SEARCH, NFR-PERF-2 |
| M3 | Investigation runs with evidence | L | M2 | FR-RUN (investigate), FR-AGENT-1/2/3/7/8/11, FR-OUTPUT-1/3 |
| M4 | Sandboxed reproduction | L | M3 | FR-EXEC, FR-VERIFY-1/3, approvals for dependencies |
| M5 | Fix and verification loop | L | M4 | FR-AGENT-4/5/6/9/10, FR-VERIFY, FR-OUTPUT-2 |
| M6 | Hardening, memory and beta | L | M5 | FR-MEM, FR-OPS-3/5/6/7, NFRs, beta metrics |
| M7 | Post-v1 scale and ecosystem | XL | M6 | Not a v1 gate |

## 2. M0: Specification and engineering skeleton

**Goal:** prove the chosen stack can be built, started, tested and operated as
one coherent repository before feature work begins.

**Deliverables**

- Approved version of this specification with owners for open decisions in
  [19](19-risks-limitations-tradeoffs.md).
- Repository skeleton from [17](17-folder-structure.md), license decision and
  contribution guide.
- CI pipeline: format, lint, Python type check, TypeScript type check, unit test
  job, dependency and license inventory, secret scan of the repository.
- Local Compose skeleton with PostgreSQL plus pgvector, Redis, MinIO and an OTel
  collector. A placeholder web and API service start and expose health.
- Migration tooling, a baseline schema and a migration check from an empty
  database.
- FastAPI app factory, OpenAPI generation, generated TypeScript client and a
  contract check.
- Next.js shell with one route, security headers at the proxy and accessibility
  lint baseline.
- Threat model review of architecture, trust boundaries and runner placement.
- Written plan for the M1 benchmark repository set and the local model
  candidates to test.

**Exit criteria**

1. A new contributor can run the documented setup from a clean clone and reach
   healthy web and API services.
2. Unit test, lint and type check jobs pass in CI for both Python and TypeScript.
3. OpenAPI generation and generated client compilation pass; a deliberate
   breaking schema change fails the contract check.
4. A migration applies to an empty database and is reversible by forward fix or
   clean rebuild in the test environment. The documented policy is forward-only
   production migrations.
5. The OTel collector receives a test trace and metric from API and web, with no
   secrets or code in attributes.
6. Secret scanning blocks a test commit containing a canary token.
7. Threat model sign-off records the runner-host requirement and residual
   shared-kernel risk.
8. The specification link check passes for all index files.

**Not claimed:** no repository ingestion, search, agent, sandbox or verified
fix exists at M0.

## 3. M1: Ingestion, snapshots and code intelligence

**Goal:** connect a repository and produce a trustworthy, searchable snapshot
with a useful dependency graph.

**Deliverables**

- Organizations, memberships, roles, local bootstrap admin, OIDC sign-in,
  sessions, CSRF protection and organization API keys.
- Projects, repositories, project-repository links, encrypted HTTPS credentials,
  sync requests and snapshot history.
- Snapshot state machine and staged Celery pipeline: validate, fetch, inventory,
  secret scan, parse, link, embed and finalize.
- Hardened Git fetch: URL validation, SSRF blocking, shallow fetch, disabled
  hooks/filters/submodules/LFS, limits and safe errors.
- Secret scanning with exclusion or redaction before any chunk, vector or
  archive is stored.
- Python, TypeScript and JavaScript Tree-sitter extraction, parse facts,
  resolver, confidence-scored edges, test mapping and configuration links.
- Code-aware chunking, local or configured embedding through the model gateway,
  pgvector storage and full-text search fields.
- Incremental refresh with parse/vector reuse and full rebuild fallback.
- Snapshot archive, manifest, artifact storage and retention-safe pruning
  groundwork.
- Web screens: sign-in, project list, repository setup, indexing progress and
  snapshot report, basic file and symbol list.
- Audit log for identity, repository, credential and sync actions; per-run usage
  storage begins here; structured logs, baseline metrics and traces.

**Exit criteria**

1. Requirements FR-AUTH-1 through FR-AUTH-6, FR-REPO-1 through FR-REPO-8,
   FR-INGEST-1 through FR-INGEST-9, and FR-INDEX-1 through FR-INDEX-5 have
   passing tests. FR-INDEX-6 and the search UI are checked at M2.
2. A clean deployment indexes the Python and TypeScript fixture repositories to
   `ready`. Search data, graph edges, chunks and vectors are queryable through
   internal services or the API read endpoints.
3. All acceptance checks in
   [09 Repository Ingestion](09-repository-ingestion.md) and
   [10 Parsing](10-parsing-and-dependency-analysis.md) pass.
4. SSRF, symlink, submodule, binary, secret canary and size-limit tests pass.
5. A failed refresh keeps the previous snapshot active. An active sync conflict
   returns 409. Retrying stages does not duplicate rows.
6. Incremental refresh of a one-file change reuses unchanged parse and vector
   data and reports reuse counts.
7. Parsing quality targets are measured: symbol precision at least 0.95, Python
   import precision at least 0.95, and call-edge precision at least 0.90 for
   confidence 0.75 or higher on the annotated sample. A miss starts a
   remediation item before M2 uses the graph for ranking.
8. The 100k-LOC ingestion benchmark result is recorded. The target is 20 minutes
   or less on reference profile B with CPU embeddings, or 10 minutes with GPU.
   A miss needs a written optimization plan before the M1 gate is signed.
9. Worker crash during fetch, parse or embedding recovery is tested. No partial
   snapshot becomes readable.
10. Cross-organization tests pass for repositories, snapshots, files, chunks,
    artifacts and credentials. Canary credentials never appear in responses,
    logs, events or artifacts.

**Not claimed:** search UI is not complete; no run, agent or sandbox execution
exists.

## 4. M2: Hybrid retrieval and code explorer

**Goal:** make the indexed snapshot genuinely useful for finding code and
understanding dependencies.

**Deliverables**

- Search API with lexical, semantic and hybrid modes, filters, excerpts, match
  reasons and degraded notices.
- Dense retrieval through pgvector with adaptive oversampling and filtered
  recall handling.
- Symbol and path lookup, pg_trgm fuzzy matching and code-aware lexical
  tokenization.
- Weighted reciprocal rank fusion, deduplication, graph expansion and optional
  local cross-encoder reranking behind configuration.
- Graph query endpoint with depth, edge-type, confidence filters, node limits
  and truncation reporting.
- Web code explorer: search bar and filters, result cards, file viewer,
  symbol outline, graph view with accessible table alternative.
- Retrieval evaluation set with gold files, symbols and tests, evaluation
  harness for Recall@10, MRR, nDCG and ablations.
- Search latency, degraded mode, candidate-count and embedding metrics.

**Exit criteria**

1. FR-SEARCH-1 through FR-SEARCH-6 pass.
2. All acceptance checks in
   [11 Hybrid Retrieval](11-hybrid-retrieval.md) pass, including scope,
   degradation, filter and determinism tests.
3. On the curated retrieval set, Recall@10 for gold files is at least 0.80. If
   the target is missed, the M2 gate is not signed; the failure analysis names
   whether chunking, parser, fusion or reranking is the main cause and sets a
   dated remediation.
4. Hybrid search p95 is below 2 seconds on the M2 reference dataset and profile
   B, or the gate records a measured exception with a performance plan before
   beta.
5. With the embedding endpoint disabled, hybrid search returns lexical and graph
   results with a degraded notice. Semantic mode returns 503
   `embedding_unavailable`.
6. The code explorer, including graph table fallback, passes a keyboard and
   screen-reader spot check for the M2 flow.
7. Retrieval ablations are recorded: lexical-only, dense-only, lexical plus
   dense, and full hybrid with graph.

**Not claimed:** agents do not yet use retrieval for runs; no execution or fix
exists.

## 5. M3: Investigation runs with evidence

**Goal:** produce evidence-backed root-cause investigations with honest outcomes,
durable progress and bounded agent behavior. No patch is written.

**Deliverables**

- Run creation, pinning, list, detail, cancel and rerun behavior for
  `investigate` mode.
- Run state machine with leases, heartbeat, reconciliation, budgets and
  append-only event stream with SSE replay.
- LangGraph investigation graph: Supervisor, Triage, Codebase Analyst,
  Investigator, Critic and Reporter; Verifier explanation for any read-only
  diagnostic execution if enabled.
- Retrieval and repository-map tools with typed arguments and scope enforcement.
- Hypotheses, evidence records with citations, structured reports and Markdown
  export.
- Web run timeline: steps, hypotheses, evidence, report, cancel and rerun.
- Usage recording per run and step; audit for run create and cancel.
- First evaluation set of investigation tasks with gold causes where available.

**Exit criteria**

1. FR-RUN-1 through FR-RUN-10 pass for `investigate` mode, except fix-only
   behavior.
2. FR-AGENT-1, FR-AGENT-2, FR-AGENT-3, FR-AGENT-7, FR-AGENT-8 and FR-AGENT-11
   pass. Every displayed confirmed claim resolves to a valid evidence record;
   unknown evidence IDs are rejected by validation.
3. A vague report ends `needs_info` with concrete missing items instead of a
   guessed cause.
4. Repository prompt-injection fixtures cannot call a disallowed tool, change
   scope, alter budgets or produce an ungrounded confirmed cause. The canary
   test passes.
5. SSE reconnect with `Last-Event-ID` replays events in order with no gaps or
   duplicates after dedupe.
6. Killing an agent worker mid-run leads to lease expiry, resume from the last
   checkpoint and no duplicate step sequences. A run never remains `running`
   without a live lease.
7. Cancelling an investigation ends it as `cancelled` with completed steps and
   partial report preserved.
8. Run budget exhaustion ends cleanly with a truthful outcome and report, not a
   crash.
9. Investigation root-cause quality is measured on the curated set with the
   two-reviewer rubric and recorded as the M3 baseline. Target for beta is 60%
   correct or mostly correct across `investigation_complete` runs.
10. Cross-tenant and artifact authorization tests pass for all run endpoints.

**Not claimed:** no sandbox execution of untrusted code, no patch generation,
no verification label.

## 6. M4: Sandboxed reproduction

**Goal:** run untrusted repository code safely and prove that a reported bug
fails on the base snapshot for a behavioral reason.

**Deliverables**

- Sandbox runner service on a dedicated runner host with private mTLS API,
  independent policy validation, execution idempotency, capacity limits and
  cleanup.
- Rootless Docker setup, pinned Python Pytest sandbox image, minimal fixed
  environment, baseline container controls and host firewall rules.
- Runner input handling: signed-URL download outside the sandbox, hash checks,
  safe workspace materialization, patch or test overlays, output redaction,
  capped upload and no URLs or secrets inside the container.
- Execution records, base reproduction flow in the fix graph, trusted Pytest
  adapter, JUnit parsing and deterministic failure classification.
- Test Author reproduction-test generation and existing-test selection with
  stability repeats.
- Dependency cache seeding, `install_dependencies` approval flow, allowlisted
  package proxy builder container and offline verification rerun.
- Execution logs, artifacts, cancellation and runner restart behavior.
- Sandbox security suite and pipeline: conformance, network, resource,
  materialization, runner API, dependency builder, secret and injection tests.
- UI: execution list and result view, approval request and decision for
  maintainers.

**Exit criteria**

1. FR-EXEC-1 through FR-EXEC-7 and FR-VERIFY-1, FR-VERIFY-3, FR-VERIFY-7,
   FR-VERIFY-8 pass at the base-reproduction level.
2. All acceptance checks in
   [13 Execution Security](13-execution-security.md) pass in the isolated lab.
   The security suite reports zero critical and zero high findings.
3. A behavioral failing repository test is recorded as reproduction. An import,
   dependency, setup or timeout error is classified as inconclusive or
   environment failure, not reproduction.
4. Generated reproduction tests that fail on base for the target reason pass
   validation. A test that passes on base is rejected. Unstable base tests are
   classified with the stability rules and cannot start a repair.
5. Every execution runs in a fresh container with no network, no capabilities,
   non-root UID, read-only root, hard resource limits and no Docker socket.
   Conformance tests inspect the real container.
6. Fork bomb, memory bomb, disk fill, output flood, symlink escape and path
   traversal tests stop at limits with the runner and host healthy.
7. Dependency builder reaches only the approved proxy destinations; scripts are
   disabled by default; verification after it runs offline. Denied or expired
   approval ends the run `needs_info`.
8. Cancelling during a sandbox run kills the container and labeled processes
   within the grace period. A runner restart produces an infrastructure error
   and leaves no resumed container.
9. Building, indexing and CI do not depend on the sandbox runner having control-
   plane database access.
10. The M4 demo shows a reproduced failing test on base with logs and JUnit
    evidence. It does not show a patch or a `verified` result.

**Not claimed:** no fix proposal, no patched verification, no `verified` label.

## 7. M5: Fix and verification loop

**Goal:** turn a reproduced bug into a bounded, independently reviewed patch
with tests and a deterministic verification label.

**Deliverables**

- Repair Planner, Patch Author, regression Test Author and Critic roles in the
  fix graph with loop routing and no-progress detection.
- Patch protocol: unified diff validation, base-commit check, scope and size
  limits, protected paths, existing-test edit flags and secret scan.
- Test overlay and unchanged base tests for regression comparison.
- Patched execution flow, regression scope selection, stability comparisons and
  new-failure detection.
- Policy engine with versioned criteria, outcomes and generated verification
  reports. Verifier explanation is narrative only.
- Outcome reporting for `verified`, `partially_verified`, `unverified` (opt-in),
  `cannot_reproduce`, `no_fix_found`, `needs_info`, `failed` and `cancelled`.
- Run detail UI: diff viewer, test and verification panels, residual risks,
  patch and Markdown report download. Rerun creates a new run.
- Feedback endpoint and UI control; engineering feedback stored for evaluation
  opt-in only.
- Dev smoke evaluation set and automated hidden-test grade report.

**Exit criteria**

1. FR-AGENT-4 through FR-AGENT-6, FR-AGENT-9 through FR-AGENT-12 as applicable,
   FR-VERIFY-2 and FR-VERIFY-4 through FR-VERIFY-9, and FR-OUTPUT-2 pass.
2. All mandatory criteria C1 through C7 in
   [14 Testing and Evaluation](14-testing-and-evaluation.md) are tested for pass,
   fail, missing evidence and unstable cases. Every outcome transition is
   covered by unit tests.
3. A patch that edits a protected file, harness, evaluation asset, existing test
   without allowance or lockfile without policy fails or is blocked. A patch
   that passes tests by weakening a test cannot receive `verified`.
4. On the dev smoke set, the team records the true resolved rate and the
   false-verified count. M5 requires zero false-`verified` labels in the audited
   smoke runs. Every `verified` outcome is confirmed by hidden tests or human
   review.
5. A reproduction that fails again only intermittently, or a patch that passes
   intermittently, cannot be labeled `verified`. The stability rules are
   enforced by policy tests.
6. On tasks with no reproducible failure, the default outcome is
   `cannot_reproduce`. With `allow_unverified` enabled and approved, the
   outcome is `unverified` and every surface shows that label.
7. Every outcome label is computed by the policy engine and reproducible from
   stored records. Changing a model explanation does not change a label.
8. Diff download, report JSON, Markdown export and artifacts match the stored
   patch, executions and hash. No v1 API pushes to Git or opens a pull request.
9. Killing a worker during patch or verification recovers without duplicate
   active executions, using execution idempotency and checkpoint resume.
10. A schema-invalid model output never becomes a patch, test or report as valid
    data.

**Not claimed:** beta readiness, scale, long-term memory, or non-Python
execution.

## 8. M6: Hardening, memory and beta

**Goal:** make v1 safe and operable for a self-hosted team and prove beta
quality on the full evaluation.

**Deliverables**

- Long-term memory: candidate and active lifecycle, validation, scopes,
  retrieval tool, promotion/retire/delete API and UI, memory usage links, memory
  evaluation with on/off ablation.
- Retention, pruning and organization or project deletion jobs with audit.
- Backup and restore jobs for PostgreSQL and object storage, restore
  verification and an operator runbook.
- Full observability pack: dashboards as code, alert rules, SLO reporting, trace
  and log sampling, health checks and maintenance heartbeats.
- Admin settings UI and API for members, API keys, credentials, model settings,
  budgets, hosted model policy, retention and usage.
- Full performance and scale test on reference profile B: 100 repositories,
  5 million chunks, 25 concurrent runs, documented runner concurrency.
- Full curated, private holdout, adversarial, retrieval and smoke evaluations
  with pinned versions and reports.
- Security audit, dependency and image vulnerability review, SBOM and license
  inventory, accessibility audit for core journeys, clean-install and upgrade
  test, user and operator documentation.
- Bug-fix polish on error states, empty states, approval expiry and partial
  reports. No new major capability.

**Exit criteria**

1. All Must requirements in [02 Requirements](02-requirements.md) for v1 are
   met, or carry an approved waiver with owner, reason and expiry. Safety and
   verification-integrity requirements are not waived.
2. Beta evaluation gates:
   - True resolved rate at least 30% on eligible tasks.
   - False-verified rate below 2%.
   - Verified precision at least 98%, with at least 25 random verified runs or
     all verified runs when fewer, plus every hidden-test failure, audited.
   - Outcome honesty at least 95% on the audit sample.
   - Root-cause correctness at least 60% for `investigation_complete`.
   - Retrieval Recall@10 at least 0.80.
   - Security suite zero critical or high findings.
3. All acceptance checks in
   [12 Agent Memory](12-agent-memory.md) and
   [13 Execution Security](13-execution-security.md) pass.
4. Performance targets in NFR-PERF-1 through NFR-PERF-5 are measured. Any miss
   has a published measurement and remediation plan. NFR-SCALE-1 through
   NFR-SCALE-3 pass on reference profile B.
5. A clean install on a separate control-plane host and runner host completes
   bootstrap, index, search, investigation, verified fix on the acceptance
   fixture, report download and audit review.
6. A backup taken during beta restores into a clean environment with matching
   artifact hashes and passes a smoke run. RPO and RTO measurements are
   recorded.
7. Core journeys pass the WCAG 2.2 AA audit and browser matrix checks.
8. Memory evaluation shows on/off results and at least one poisoning test
   passes. Memory does not change verification outcomes or criteria.
9. Permission matrix tests cover every role and route, including API keys not
   being able to decide approvals and the last-owner protection.
10. Release notes list known limitations, supported languages, repository
    envelope, supported Python versions and the shared-kernel Docker risk.

**Not claimed:** guaranteed repair rate, production auto-merge, HA operation or
microVM isolation.

## 9. M7: Post-v1 scale and ecosystem

M7 items are not part of the v1 gate. Each needs its own design update.

| Item | Reason to add it | Entry condition |
| --- | --- | --- |
| TypeScript and JavaScript test execution adapters | The index supports these languages, and many user repositories need them. | Sandbox security suite stable; adapter protocol proven with Pytest; new image and parser policy. |
| Opt-in branch or pull request publishing | Users want a review link instead of a patch download. | Explicit approval, write-scoped credential, audit, dry-run diff match, no auto-merge, and a separate threat model. |
| Multi-repository projects | Cross-service bugs need several pinned snapshots. | Data and run context design for multiple snapshots, cross-repo graph resolution and verification scope. |
| Stronger isolation: microVM or user-space kernel | Untrusted public code at scale needs a stronger boundary than shared kernel. | Benchmark startup overhead, compatibility and cost; new runner profile and conformance suite. |
| Kubernetes HA reference | Larger teams need replica and failover management. | Backup and restore drills pass; NetworkPolicies and restricted pod security proven. |
| Commit history and blame evidence | Some investigations benefit from change history. | Fetch cost and privacy review; history tool with citations and limits. |
| Automatic memory promotion for low-risk types | Reduces reviewer effort if memory proves reliable. | Memory ablation shows benefit; poisoning controls; new policy and audit. |
| Larger repositories and multi-deployment search scaling | Beyond v1 scale envelope. | Measured bottleneck; partitioned vector store or dedicated retrieval service design. |
| SSO group mapping and SCIM provisioning | Enterprise identity lifecycle. | OIDC production experience; audit and role mapping design. |
| Air-gapped install bundle | Restricted environments. | Offline mirror, model weights, backup and upgrade procedure validated. |

## 10. Cross-milestone definition of done

Every change that claims to complete a requirement also includes:

- Passing tests at the appropriate level and a requirement ID in the change
  description.
- API schema update and regenerated client when the public contract changes.
- Authorization checks for the new resource or action and a cross-tenant test.
- Safe error codes, redaction and no secret or code in logs, events or traces.
- Metrics and trace spans for new background work and failure modes.
- Migration with expand-contract compatibility when data changes.
- Documentation update when behavior, limits, operations or user steps change.
- A feature flag or off-by-default path when the work is not yet ready for the
  milestone demo. Incomplete behavior is never exposed as a verified result.
- Security review for runner, credential, model egress, sandbox image or
  permission changes.

## 11. Gate evidence and sign-off

A milestone gate is signed by product, engineering and security owners after
reviewing:

1. A demo on a clean deployment, using seeded fixture data.
2. Links to automated test reports and coverage of the mapped requirement IDs.
3. The evaluation report for the milestone with pinned versions and all
   exclusions.
4. Security suite result and unresolved findings with owners.
5. Performance measurements on the reference profile.
6. A list of known limitations and any waiver with expiry.

A gate with a failed safety or integrity criterion cannot be signed. A missed
performance or quality target can be signed only with a written remediation
plan, an owner, a due date and a re-check date.

## 12. Critical path and roadmap risks

- **M1 fetch and parsing quality** limits retrieval, investigation and fix
  quality. Do not trade away the incremental and limits testing to reach M2.
- **Evaluation data collection** takes longer than expected because repositories
  need offline environments and gold tests. Start the dataset in M1 so M2 has a
  retrieval set and M3 has investigation tasks.
- **Local model choice** can change the achievable score in M3 and M5. Run a
  model bake-off in M1 on a small task sample. Do not promise a beta rate before
  that measurement.
- **M4 security gate** must not be compressed. M5's verification claims rely on
  the sandbox and trusted harness being trustworthy.
- **Offline dependency coverage** is the most common source of ineligible
  tasks. Invest early in a reproducible cache and a clear `needs_info` path
  with dependency evidence.
- **False verification** is the main trust risk. If the dev smoke set produces
  any false `verified` label, fix policy or test harness before adding
  features.
