# 02. Requirements

| Field | Value |
| --- | --- |
| Status | Design baseline. No requirement is implemented. |
| Version | 0.1 |
| Priority | Must, Should or Could for the milestone shown |
| Related | [01 PRD](01-product-requirements.md), [18 Milestones](18-milestones-and-acceptance.md) |

Requirement IDs are stable. "M" values refer to milestones in
[18](18-milestones-and-acceptance.md). A requirement marked v1-Future is outside
the v1 release gate.

## 1. Functional requirements

### 1.1 Identity and access (`FR-AUTH`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-AUTH-1 | Must | M1 | The system must support organizations and memberships. Every project, repository, run, artifact and memory belongs to exactly one organization. |
| FR-AUTH-2 | Must | M1 | The system must support a bootstrap local administrator account with securely hashed passwords, and OIDC authorization-code sign-in with PKCE for team deployments. |
| FR-AUTH-3 | Must | M1 | The system must enforce five roles: owner, admin, maintainer, member and viewer. Permission checks apply to every API endpoint and artifact download. |
| FR-AUTH-4 | Must | M1 | The system must support organization-scoped API keys. Only a hash of the key is stored. A key has scopes, an optional expiry and a revocation state. |
| FR-AUTH-5 | Must | M1 | The system must deny cross-organization reads and writes. Integration tests must cover each resource type with a user from another organization. |
| FR-AUTH-6 | Must | M1 | Browser authentication must use an HTTP-only, Secure, SameSite session cookie with CSRF protection on state-changing requests. |

### 1.2 Projects, repositories and credentials (`FR-REPO`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-REPO-1 | Must | M1 | A user with the correct role must be able to create, rename, archive and list projects inside an organization. |
| FR-REPO-2 | Must | M1 | A maintainer must be able to connect an HTTPS Git repository by URL and select a default branch or commit. |
| FR-REPO-3 | Must | M1 | Private repositories must use an organization credential. Credential values are write-only, encrypted at rest and never returned by any API. |
| FR-REPO-4 | Must | M1 | A user must be able to request a sync for a branch or commit. Only one sync may be active per repository; a second request returns a conflict. |
| FR-REPO-5 | Must | M1 | The system must reject clone URLs that use unsupported schemes or resolve to loopback, link-local, metadata or private addresses, unless an operator allowlist explicitly permits them. |
| FR-REPO-6 | Must | M1 | Repository metadata must show sync state, latest ready snapshot, last error and the active snapshot used for new runs. |
| FR-REPO-7 | Should | M1 | A maintainer must be able to unlink a repository from a project without deleting the organization's other projects. Run history stays readable. |
| FR-REPO-8 | Must | M1 | The system must enforce configurable limits on repository size, file count and file size, and must report skipped or rejected content. |

### 1.3 Ingestion and snapshots (`FR-INGEST`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-INGEST-1 | Must | M1 | Each successful ingestion must create an immutable snapshot tied to one commit SHA, one pipeline version and one manifest. |
| FR-INGEST-2 | Must | M1 | Ingestion must run in observable stages: validate, fetch, inventory, secret scan, parse, link, embed and finalize. Progress and stage state are visible in the API and UI. |
| FR-INGEST-3 | Must | M1 | A snapshot must become `ready` only after all required stages succeed. Partial or failed indexes must never serve retrieval or runs. |
| FR-INGEST-4 | Must | M1 | Ingestion must scan for secrets and must exclude or redact matches before chunks, embeddings, logs, events or prompts are written. |
| FR-INGEST-5 | Must | M1 | Ingestion must skip binary files, vendored directories, generated files, files over the size limit and ignored paths according to policy. The snapshot report must list counts and reasons. |
| FR-INGEST-6 | Must | M1 | Ingestion tasks must be idempotent and retryable. Retries must not create duplicate files, chunks, embeddings or events. |
| FR-INGEST-7 | Must | M1 | The system must support incremental refresh from a previous ready snapshot. It must reuse parse and embedding results for unchanged content and must fall back to a full rebuild when reuse is unsafe. |
| FR-INGEST-8 | Must | M1 | A failed refresh must leave the previous ready snapshot active. |
| FR-INGEST-9 | Should | M1 | The system must record a manifest with path, content hash, size, language, inclusion state and skip reason for every inventoried file. |

### 1.4 Code parsing and dependency analysis (`FR-INDEX`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-INDEX-1 | Must | M1 | The system must parse Python, TypeScript and JavaScript with Tree-sitter and store files, symbols, line ranges, signatures and containment. |
| FR-INDEX-2 | Must | M1 | The system must extract import edges, containment edges, call edges, inheritance edges, test links and configuration links. Every edge must carry its type, source and confidence. |
| FR-INDEX-3 | Must | M1 | Unresolved or ambiguous links must be stored as candidates or external references. They must not be shown as certain dependencies. |
| FR-INDEX-4 | Must | M1 | Parse errors must be recorded per file. A file with parse errors must keep a generic chunk fallback and must show reduced confidence. |
| FR-INDEX-5 | Must | M1 | The system must link tests to tested symbols with file-level confidence and, where resolvable, symbol-level confidence. |
| FR-INDEX-6 | Must | M2 | Index records must record the parser and chunker version that produced them so a rebuild can be detected. |

### 1.5 Retrieval and code exploration (`FR-SEARCH`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-SEARCH-1 | Must | M2 | Users and agents must be able to search a ready snapshot with lexical, semantic or hybrid mode. The default is hybrid. |
| FR-SEARCH-2 | Must | M1 | Search must support filters for language, path prefix, file, symbol kind, test-only and chunk type. |
| FR-SEARCH-3 | Must | M2 | Each search result must include path, line range, symbol, content excerpt, fused score and a short match explanation. |
| FR-SEARCH-4 | Must | M2 | Users must be able to request a dependency neighborhood for a file or symbol, with depth, edge types and confidence filters. |
| FR-SEARCH-5 | Must | M2 | Hybrid search must combine lexical, vector and graph signals. It must return lexical-only results with a degraded notice when the embedding service is unavailable. |
| FR-SEARCH-6 | Should | M2 | Search must be limited to the caller's organization and must never return chunks from a non-ready snapshot. |

### 1.6 Runs (`FR-RUN`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-RUN-1 | Must | M3 | A member must be able to create an `investigate` run or a `fix` run with a title and problem statement, optional context, and an explicit or latest-ready snapshot. |
| FR-RUN-2 | Must | M3 | A run must pin its snapshot, graph version, prompt versions, policy version and model routing profile at creation, and must not change them later. |
| FR-RUN-3 | Must | M3 | Run creation must accept an idempotency key. A repeated request with the same key and body returns the same run. |
| FR-RUN-4 | Must | M3 | The system must enforce run state transitions and show status, outcome, current step, budget use and errors. |
| FR-RUN-5 | Must | M3 | A user must be able to cancel a run. Cancellation must stop further agent steps and signal active sandbox executions to stop. |
| FR-RUN-6 | Must | M3 | A user must be able to rerun a completed run. A rerun creates a new run and may select a new snapshot. |
| FR-RUN-7 | Must | M3 | Runs must have configurable limits for wall time, graph steps, model tokens, patch attempts, test attempts, critic loops and sandbox seconds. Defaults are defined in [06](06-multi-agent-orchestration.md). |
| FR-RUN-8 | Must | M3 | A run must emit a durable, ordered event stream that clients can resume after disconnect. |
| FR-RUN-9 | Must | M3 | A run that loses its worker must resume from the last committed checkpoint or fail with a clear infrastructure error. It must not stay `running` without a live lease. |
| FR-RUN-10 | Must | M3 | Users must be able to list runs by project, status, outcome and date, and view the full step timeline. |

### 1.7 Agents (`FR-AGENT`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-AGENT-1 | Must | M3 | The Triage role must turn the problem statement into symptoms, scope, missing information, acceptance checks and a recommended mode. |
| FR-AGENT-2 | Must | M3 | Every root-cause claim and plan item must cite evidence IDs that resolve to a snapshot location, execution result or artifact. |
| FR-AGENT-3 | Must | M3 | The Investigator must record hypotheses with status, confidence, rationale and supporting or opposing evidence. |
| FR-AGENT-4 | Must | M5 | The Repair Planner must state the intended behavior change, files in scope, risks, non-goals and verification approach before a patch is written. |
| FR-AGENT-5 | Must | M5 | The Patch Author must produce a unified diff against the pinned snapshot. Patch paths, size and protected-file rules are enforced by deterministic validators, not by prompt text alone. |
| FR-AGENT-6 | Must | M5 | The Test Author must produce reproduction or regression tests with a stated purpose, target symbols and expected base failure. |
| FR-AGENT-7 | Must | M3 | Agents must use only registered tools with validated arguments. They must not receive a free-form shell, database credentials, object-storage secrets or the Docker socket. |
| FR-AGENT-8 | Must | M3 | Agent loops must be bounded by graph rules and run budgets. A no-progress detector must stop repeated attempts with the same failure signature. |
| FR-AGENT-9 | Must | M5 | An independent Critic review must check scope, correctness risks, evidence quality, test validity and policy compliance before a patch can be verified. |
| FR-AGENT-10 | Must | M5 | In `fix` mode, the run must not claim a fix without a reproduction failure observed on the base snapshot. If reproduction fails after the test-attempt limit, the default outcome is `cannot_reproduce`. |
| FR-AGENT-11 | Must | M3 | Each step must record the model key, prompt version, input and output token counts, latency, validation result and retries. |
| FR-AGENT-12 | Should | M5 | If the organization enables unverified proposals and an authorized approver allows it, a fix run without a valid reproduction may continue to produce a patch labeled `unverified`. This path must be visibly marked in the API, UI and report. |

### 1.8 Sandbox execution and verification (`FR-EXEC`, `FR-VERIFY`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-EXEC-1 | Must | M4 | All repository code, generated tests and patches must execute in a fresh sandbox container on a dedicated runner host. |
| FR-EXEC-2 | Must | M4 | Sandboxes must run without network access by default, without Linux capabilities, as a non-root user, with a read-only root filesystem and with CPU, memory, process and disk limits. |
| FR-EXEC-3 | Must | M4 | Every execution must have a wall-time limit and an output-size limit. Cancellation must terminate the container and all of its processes. |
| FR-EXEC-4 | Must | M4 | Execution inputs and outputs must use scoped, short-lived object-storage URLs. Logs and test results must be capped, redacted and stored as artifacts. |
| FR-EXEC-5 | Must | M4 | Execution requests must be idempotent by execution ID. A retried request must not start a second container for the same active execution. |
| FR-EXEC-6 | Must | M4 | A missing dependency may be installed only in a separate approved dependency phase through an allowlisted package proxy. Verification runs offline after the dependency cache is built. |
| FR-EXEC-7 | Must | M4 | The runner must reject images that do not match an allowlisted digest and policy profile. |
| FR-VERIFY-1 | Must | M4 | A base execution must run on the clean snapshot with a test overlay and record the exact test outcomes. |
| FR-VERIFY-2 | Must | M5 | A patched execution must run in a new sandbox with the patch applied. Verification must compare test identities between base and patched runs. |
| FR-VERIFY-3 | Must | M5 | Only a behavioral failure, such as an assertion failure, counts as reproduction. Import, setup, dependency and environment errors must be classified as inconclusive or infrastructure errors. |
| FR-VERIFY-4 | Must | M5 | A patch may be labeled `verified` only when all mandatory criteria in [14](14-testing-and-evaluation.md) pass. A deterministic policy engine computes the label. |
| FR-VERIFY-5 | Must | M5 | A generated test claimed as a reproduction or regression test must fail on base and pass on the patched snapshot. |
| FR-VERIFY-6 | Must | M5 | Regression checks must compare patched outcomes with baseline outcomes. New failures block `verified`; pre-existing failures are listed and excluded. |
| FR-VERIFY-7 | Must | M5 | Patches that change the trusted harness, sandbox policy, protected test configuration or evaluation assets must be rejected or routed to a blocking policy path. |
| FR-VERIFY-8 | Must | M5 | Flaky or non-deterministic tests must not be silently retried until they pass. Verification must record repeat runs and mark unstable results as inconclusive. |
| FR-VERIFY-9 | Must | M5 | Every verification report must list each criterion, its pass or fail state, the supporting execution IDs and any limits or residual risks. |

### 1.9 Memory and feedback (`FR-MEM`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-MEM-1 | Must | M6 | The system must store long-term memories scoped to organization, project or repository, with type, provenance, confidence, status and optional expiry. |
| FR-MEM-2 | Must | M6 | New memories must be validated before use. They must not contain secrets, raw model guesses without provenance, or instructions that override policy. |
| FR-MEM-3 | Must | M6 | Memory retrieval must be organization-scoped and must not cross tenants. Memory is context, not evidence, and cannot satisfy a verification criterion. |
| FR-MEM-4 | Must | M6 | Users must be able to list, inspect, retire and delete memories for their organization. |
| FR-MEM-5 | Should | M6 | Users must be able to give a rating and reason on a run. Feedback is linked to the run and used in evaluation only with explicit opt-in. |

### 1.10 Outputs and operations (`FR-OUTPUT`, `FR-OPS`)

| ID | Priority | M | Requirement |
| --- | --- | --- | --- |
| FR-OUTPUT-1 | Must | M3 | Every terminal run must have a structured report with summary, root cause or blocker, evidence, changes, tests, verification outcome, residual risks and limits. |
| FR-OUTPUT-2 | Must | M5 | Users must be able to read the diff in the UI and download the patch, report and selected artifacts with authorization checks. |
| FR-OUTPUT-3 | Must | M3 | A run may end without a fix. The report must clearly separate confirmed facts, rejected hypotheses and open questions. |
| FR-OPS-1 | Must | M1 | The system must record model usage, sandbox seconds and per-run cost estimates when a price table is configured. |
| FR-OPS-2 | Must | M1 | The system must write an append-only audit log for authentication, membership, credential, repository, run, approval, memory deletion and data-export events. |
| FR-OPS-3 | Must | M1 | Administrators must be able to configure retention for snapshots, runs, events, artifacts and audit logs, and trigger deletion. |
| FR-OPS-4 | Must | M1 | The system must expose liveness and readiness endpoints and component health for database, Redis, object storage, workers, model gateway and sandbox runner. |
| FR-OPS-5 | Must | M1 | Deployment administrators must be able to configure model endpoints, provider keys, hosted-model capability and network policy through deployment settings. Organization administrators must be able to select allowed model profiles, per-role routing, budget caps and whether hosted models are allowed for the organization. Hosted models are disabled by default at both levels. |
| FR-OPS-6 | Must | M6 | Operators must be able to back up and restore all product data and validate the restore. |
| FR-OPS-7 | Must | M6 | The system must expose an evaluation harness interface to run curated datasets, record prompt and model versions and produce machine-readable reports. This is an operator tool, not a v1 end-user screen. |

## 2. Non-functional requirements

| ID | Category | Requirement and target | Verification |
| --- | --- | --- | --- |
| NFR-REL-1 | Reliability | PostgreSQL is the source of truth for run, step, snapshot and execution state. A Redis restart must not lose accepted work. | Chaos test: flush Redis while jobs are queued; reconciler recovers. |
| NFR-REL-2 | Reliability | A lost worker or runner must not leave a run permanently `running`. Leases must expire and trigger resume or a clear failure. | Kill worker and runner during integration runs. |
| NFR-REL-3 | Reliability | Reference single-host deployment targets 99.5% monthly API availability, excluding planned maintenance. The HA layout targets 99.9%. These are targets, not measured claims. | Monitoring over a beta period. |
| NFR-REL-4 | Recovery | Default backup targets are RPO 24 hours and RTO 4 hours. Optional WAL archiving lowers RPO; operators may set stricter targets. | Restore drill in M6. |
| NFR-PERF-1 | Performance | On reference profile B (16 vCPU, 64 GB RAM, local SSD, optional 24 GB GPU), authenticated reads have p95 below 300 ms and writes below 500 ms, excluding background work. | Load test with seeded data. |
| NFR-PERF-2 | Performance | Hybrid search over a 250k-LOC repository has p95 below 2 seconds. First useful SSE event arrives within 2 seconds of the first step. | Load and UI timing tests. |
| NFR-PERF-3 | Performance | A warm-image sandbox starts in p95 15 seconds or less. Cold image pull time is measured separately and excluded from the start target. | Runner benchmark. |
| NFR-PERF-4 | Performance | A fix run on the reference profile has a median time to terminal result of 15 minutes or less, within default budgets. | Benchmark and production telemetry. |
| NFR-PERF-5 | Performance | A 100k-LOC Python repository is ready for search within 20 minutes on reference profile B using CPU embeddings, or 10 minutes with the reference GPU. | Ingestion benchmark in M1; target adjusted only with recorded evidence. |
| NFR-SCALE-1 | Scale | v1 validates one deployment with up to 100 active repositories, 5 million chunks and 25 concurrent runs across the deployment. | Scale test in M6. |
| NFR-SCALE-2 | Scale | The reference repository limit for v1 is 250k tracked LOC, 1 GB packed Git data and 200k files, configurable by an operator. Larger repositories are reported as out of envelope, not partially indexed as ready. | Envelope tests and ingestion reporting. |
| NFR-SCALE-3 | Scale | Each reference runner host supports at least 4 concurrent sandbox containers with the default 2 vCPU and 4 GB RAM limit. Operators set lower or higher limits based on capacity. | Runner concurrency test. |
| NFR-SEC-1 | Security | Every request must be authenticated except health, version and sign-in routes, and must be authorized for the target organization and action. | Route inventory test and security review. |
| NFR-SEC-2 | Security | Secrets must be encrypted at rest with envelope encryption. The master key must not be stored in the database. Logs, events, artifacts and prompts must pass redaction before storage. | Secret-injection test across all channels. |
| NFR-SEC-3 | Security | Sandbox defaults must include no network, no Linux capabilities, `no-new-privileges`, non-root UID, read-only root, seccomp, PID limit, memory limit, CPU limit, disk limit and a hard timeout. | Policy conformance test and escape suite. |
| NFR-SEC-4 | Security | Neither agent workers nor sandboxes may access the Docker socket. Only the runner service on a dedicated host may start sandbox containers. | Deployment audit and runtime probe. |
| NFR-SEC-5 | Security | Git fetch must block SSRF targets, unsupported protocols, submodule recursion, LFS smudge and repository hooks. | SSRF and malicious-repository tests. |
| NFR-SEC-6 | Security | Critical vulnerabilities in shipped images must be remediated within 7 days and high vulnerabilities within 30 days of a confirmed fix. | Image scan records and release checklist. |
| NFR-SEC-7 | Security | All mutating API calls must be audit-logged with actor, organization, action, target and outcome. Audit records are append-only for application roles. | Audit coverage test. |
| NFR-PRIV-1 | Privacy | Code must not be sent to any hosted model unless an administrator enables hosted models and accepts the provider configuration. | Automated network and gateway test with hosted models disabled. |
| NFR-PRIV-2 | Privacy | RepoMind must not use customer code to train models. Provider contracts, when hosted models are enabled, must be documented by the operator. | Configuration review and documentation. |
| NFR-PRIV-3 | Privacy | Deleting an organization must immediately revoke access, then purge primary data within 30 days. Backups expire by the backup retention policy. | Deletion audit and restore check. |
| NFR-USE-1 | Usability | Core journeys must meet WCAG 2.2 AA checks for keyboard use, focus, labels, contrast and status announcements. | Accessibility audit in M6. |
| NFR-USE-2 | Usability | The UI must support current and previous major versions of Chromium, Firefox and Safari. Desktop widths from 1024 px must support all v1 workflows. | Browser test matrix. |
| NFR-OBS-1 | Observability | Every run, step, tool call, model call, execution and artifact access must be traceable by `run_id`, `step_id` and trace ID without logging code or secrets by default. | Trace and log audit. |
| NFR-OBS-2 | Observability | Metrics must avoid high-cardinality labels such as run ID, user ID or repository path. | Metric review and label lint. |
| NFR-REPRO-1 | Reproducibility | A run must pin snapshot, graph version, prompt hashes, policy version, model routing profile and sandbox image digests. | Run record inspection test. |
| NFR-REPRO-2 | Reproducibility | Model outputs are not assumed deterministic. Resume must reuse stored completed step outputs; replay from an earlier step must be labeled as a new attempt. | Resume and replay tests. |
| NFR-COST-1 | Cost | Core v1 capabilities must operate with open-source software and no paid API. Model compute hardware is an operator cost. | Dependency and configuration audit. |
| NFR-COST-2 | Cost | Cost estimates must appear only when an administrator supplies a price table. Local model inference must not be shown as a fabricated currency cost. | UI and API check. |
| NFR-PORT-1 | Portability | The reference install must run on Linux x86_64 with Docker Compose. Kubernetes manifests are optional. | Clean-install test on both layouts when M7 begins. |
| NFR-MAINT-1 | Maintainability | The API contract must be defined by OpenAPI 3.1 and the web client must be generated from it. Database changes must use forward migrations with an expand-contract process. | Contract check and migration review. |
| NFR-MAINT-2 | Maintainability | Dependencies must use OSI-approved licenses. Components under AGPL, SSPL or similar strong network-copyleft terms need architecture and legal review before adoption. | License inventory and SBOM review. |
| NFR-COMPAT-1 | Compatibility | v1 sandbox images must support at least Python 3.11 and 3.12 with Pytest. Operators may add curated Python images with other supported versions. | Image matrix test. |

## 3. Data and retention defaults

| Data class | Default retention | Configurable | Notes |
| --- | --- | --- | --- |
| Ready snapshots | Last 3 plus snapshots pinned by retained runs | Yes | Unpinned older snapshots are pruned by maintenance jobs. |
| Run records, steps, reports | 90 days | Yes | Deleting a run removes its unshared artifacts. |
| Raw repository archives | Kept while the snapshot is active or pinned by a retained run; otherwise prunable after 30 days without use | Yes | Needed to materialize sandboxes. Regenerate a missing archive from the pinned commit only when a new run on that snapshot is requested. |
| Execution logs and JUnit output | 30 days | Yes | Redacted and size-capped. |
| Run events | 90 days | Yes | Durable order supports SSE resume. |
| Agent message records | 30 days | Yes | Redacted model and tool records for audit and debugging. |
| Audit logs | 365 days | Yes | Append-only. Legal holds override deletion. |
| Memories | Until expired or deleted | Yes | Candidate memories expire in 30 days if not activated. |
| Redis data | Ephemeral | Not applicable | No source-of-truth data. |

## 4. Requirement rules

1. A Must requirement that cannot be met blocks its milestone gate.
2. A target marked "target" needs a measurement method before it can be called met.
3. New requirements need an ID, a priority, a milestone, an acceptance method and an owner.
4. A change to a verification rule requires a corresponding update to
   [14 Testing and Evaluation](14-testing-and-evaluation.md) and a new policy version.
