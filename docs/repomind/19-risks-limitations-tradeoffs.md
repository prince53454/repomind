# 19. Risks, Limitations and Architectural Trade-offs

| Field | Value |
| --- | --- |
| Status | Planned analysis. No risk control is claimed as implemented or measured. |
| Version | 0.1 |
| Related | [01 PRD](01-product-requirements.md), [03 Architecture](03-system-architecture.md), [13 Security](13-execution-security.md), [14 Evaluation](14-testing-and-evaluation.md) |

## 1. How to read this document

The design favors trustworthy, verifiable work over impressive-looking claims.
That choice has costs: narrower language coverage, more steps, more human gates
and more infrastructure than a chat-based coding assistant. This document
records the main risks, the limits users should expect, and the trade-offs
accepted in this version.

Likelihood and impact use High, Medium and Low. A residual risk is what remains
after the planned controls. Residual risk is never zero.

## 2. Risk register

| ID | Risk | Likelihood | Impact | Controls in this design | Residual risk |
| --- | --- | --- | --- | --- | --- |
| R-01 | Wrong root cause or wrong fix looks convincing. | High | High | Evidence citations, hypotheses with support and contradiction, reproduction on base, tests, Critic review, deterministic policy, human review of report. | Models can still be persuasive and wrong. Verification is bounded by tests and scope. |
| R-02 | False `verified` label from weak, missing or overfitted tests. | Medium | Critical | Fail-to-pass and regression criteria, generated tests must fail on base, unchanged base tests, protected test files, Critic checks, hidden tests and human audit in evaluation. | Tests can be vacuous or application code can detect tests. False-verified target is below 2%, not zero. |
| R-03 | Flaky tests create fake reproductions or fake passes. | High | High | Repeated fresh-container runs, stability rules, `inconclusive` and flaky notes, no retry-until-green. | Some flakiness will be missed or stop useful runs. |
| R-04 | Repository environment cannot be reproduced offline. | High | High | Lockfile inspection, approved dependency cache, builder proxy with approval, dependency failure classes, `needs_info` with missing package evidence. | Native libraries, private packages, external services and hardware-dependent tests will block some runs. |
| R-05 | Local open-weight models are too weak or too slow. | Medium | High | Role-based tiers, model profile abstraction, optional hosted models off by default, fallback profiles, budget caps, bake-off in M1. | Private deployments may resolve fewer tasks than hosted models. Operators bear hardware cost. |
| R-06 | Prompt injection from repositories, issues, logs or tests changes agent behavior. | High | High | Fixed instruction hierarchy, code-as-data delimiters, tool allowlist, typed tools, no shell, bounded patches, protected harness, independent Critic, deterministic policy, no sandbox network, canary tests. | A model can still choose bad but allowed actions or write a misleading narrative. |
| R-07 | Malicious or buggy code escapes the sandbox and reaches the host or other tenants. | Low to Medium | Critical | Dedicated runner hosts, rootless Docker, no capabilities, seccomp, LSM, read-only root, no network, strict mounts, limits, no Docker socket or credentials, conformance and escape tests, kill switch. | Containers share the host kernel. Kernel or runtime vulnerabilities remain. MicroVM isolation is not in v1. |
| R-08 | Secret leak through logs, prompts, embeddings, artifacts or model egress. | Medium | Critical | Secret scan before indexing and egress, full-file exclusion for high-confidence matches, redaction handlers, no host secrets in sandbox, canary tests, hosted models off by default. | Detection is incomplete. A secret can still leak through a pattern the scanner misses or through a hosted provider when enabled. |
| R-09 | Cross-tenant data access through an authorization bug. | Low to Medium | Critical | Organization ID on all tenant rows, permission checks, RLS as a second layer, cross-tenant tests per resource, artifact authorization, path and key checks. | A new endpoint or maintenance job can introduce a gap. Continuous tests and review are required. |
| R-10 | Supply-chain compromise in base images, packages, extensions or model weights. | Medium | High | Pinned image digests, SBOM, image scanning, lockfile integrity, allowlisted registries, install scripts off by default, signed or verified artifacts, no repository-controlled image builds. | A compromised allowed package can still run inside the sandbox during tests and can influence results. |
| R-11 | Model or sandbox cost and latency exceed expectations. | Medium | Medium | Budget caps, role tiers, context limits, embedding reuse, concurrency limits, early stop, cost only when prices configured. | Complex tasks may hit budgets without a fix. Local GPU capacity is a capital cost. |
| R-12 | Scale limits are hit early: pgvector memory, index size, Postgres CPU, ingestion time. | Medium | High | Documented v1 envelope (250k LOC, 100 repositories, 5M chunks), halfvec HNSW, snapshot pruning, benchmarked M1/M6 gates, scale-out workers and runners. | Larger monorepos or deployments need partitioned indexing, read replicas or a dedicated vector store. |
| R-13 | Dependency and call graph is incomplete or wrong for dynamic code. | High | Medium | Confidence-scored edges, explicit unresolved candidates, source labels, multiple signals in retrieval, text search fallback, tests as behavior evidence. | Python and JavaScript dynamic features will always cause misses. The graph cannot be treated as complete. |
| R-14 | Benchmark contamination or overfitting inflates quality. | High | High | Private holdout, post-cutoff tasks or behavior-equivalent variants, hidden tests, contamination flags, no tuning on holdout, failed-run accounting, human audit. | Public repositories may be memorized. Private datasets are smaller and costly to build. |
| R-15 | Two orchestration systems (Celery and LangGraph) create version, lease and retry bugs. | Medium | High | Database leases, idempotent tools, checkpoint version pinning, drain on upgrade, tests for worker kill, duplicate delivery and version mismatch. | Operational complexity remains higher than a single scheduler. |
| R-16 | Backup or restore loses consistency between PostgreSQL and object storage. | Medium | High | Paired backup points, artifact hash checks after restore, restore drills, incomplete artifacts never count as pass, RPO/RTO targets. | Recovery point mismatch can force reruns or mark runs incomplete. |
| R-17 | Open-source license or maintenance problem in a dependency. | Medium | Medium | OSI license inventory, AGPL/SSPL review, SBOM, pinned versions, boundaries that allow replacing parsers, model gateway and UI libraries. | A key project can be abandoned or change license. RepoMind's own license is undecided. |
| R-18 | Model provider or runtime API drift breaks routing. | Medium | Medium | OpenAI-compatible adapters, capability probes, profile configs, contract tests with fake providers, fallback profiles. | Local runtime upgrades still require compatibility testing and occasional adapter changes. |
| R-19 | Approval fatigue: users approve dependency installs without reading. | Medium | High | Exact scope, package list or count, lockfile hash, expiry, separate builder, audit, optional single-approver requirement. | People can still click approve. Frequent prompts reduce autonomy value. |
| R-20 | SSE connections or event volume strain API and proxy. | Medium | Medium | Per-replica caps, heartbeats, polling fallback, durable event log, no token streaming, proxy buffering disabled, compression off for events. | Thousands of concurrent live viewers need a dedicated event path. |
| R-21 | Memory stores stale or poisoned guidance. | Medium | High | Candidates require human promotion in v1, provenance, validation against embedded authority, scope precedence, expiry, conflict rules, ablation and poisoning tests. | Reviewers can miss subtle bad guidance. Stale notes can still distract. |
| R-22 | Retained snapshots and chunk copying grow the database quickly. | Medium | Medium | Prune to active plus recent plus pinned snapshots, retention defaults, copy-on-write chunks, storage metrics. | First indexing and high sync frequency need capacity planning. Retention deletes history users may want. |
| R-23 | Accessibility or error UX degrades trust during long runs. | Medium | Medium | Run timeline, status live region, explicit limits, outcome honesty, loading and error states, WCAG 2.2 AA audit in M6. | Graph views and dense evidence screens are hard to make fully accessible. |
| R-24 | Team scope expands faster than verification quality. | Medium | High | Milestone gates, Must requirements, explicit non-goals, no auto-push in v1, policy versioning, safety gates cannot be waived. | Stakeholders may still push for flashy autonomy before trust is proven. |
| R-25 | Windows or non-Linux operator environments add support burden. | Medium | Low | Document Linux x86_64 with Docker as the supported v1 server. | No plan for Windows-native servers. |

## 3. Explicit product and technical limitations

These are limits by design in v1. They are not defects to hide.

| Area | v1 limitation | Consequence |
| --- | --- | --- |
| Test execution languages | Python with Pytest only. TypeScript and JavaScript are analyzed but not executed. | Fix runs on other repositories can investigate or index, but cannot reach `verified` in v1. |
| Repository count | One primary repository per project. | Cross-repository bugs and changes are out of scope. |
| Git protocol | HTTPS only. SSH keys and GitHub App installation are not in v1. | Some private repositories need an HTTPS token. |
| Git history | Shallow fetch by default; no blame or commit-history evidence. | Root-cause reports use current code, tests and run records, not who changed a line. |
| Dependency installs | Offline first; approved proxy-only builder with scripts off by default. | Some legitimate projects cannot run in v1 without an operator profile or cache extension. |
| Verification meaning | `verified` means the defined tests passed on the pinned snapshot within scope. | It does not prove the absence of all defects or hidden regressions. |
| Isolation | Shared-kernel Docker containers. | Suitable for trusted team repositories under a dedicated-host boundary; not a hard guarantee for hostile public code at scale. |
| Models | Local open-weight models by default, optional hosted models require explicit enablement. | Quality, context size and speed depend on operator hardware. |
| Memory | Only human-promoted memories are active; no automatic learning from runs. | Memory improves slowly and needs maintenance effort. |
| Remote actions | No push, pull request, merge or deploy in v1. | Users apply patches themselves. |
| Chat | No general conversation or free-form code generation outside a run. | RepoMind is a workflow product, not a chat assistant. |
| Scale | Validated envelope is 100 repositories, 5M chunks, 250k LOC per repository, 25 concurrent runs. | Larger use needs tuning or a later scale design. |
| Deployment | Linux x86_64 Docker Compose reference; Kubernetes optional in M7. | No Windows-native server, no managed SaaS. |
| Compliance | No SOC 2, ISO 27001, HIPAA or other certification claimed. | Regulated users must perform their own assessment. |
| Air-gapped install | Same components with mirrored images and models, tested in M7. | Offline upgrades and certificate handling need operator work. |
| Mobile UI | Desktop web browser workflows. | Small-screen triage and review may be poor. |
| Determinism | Model output is not deterministic. Runs reuse stored step outputs for resume. | Replaying a run can produce a different result and cost more tokens. |

## 4. Architectural trade-offs

### 4.1 PostgreSQL for relational, full-text, vectors and checkpoints

**Decision:** use one PostgreSQL database with pgvector, pg_trgm and tsvector
instead of a separate search cluster, vector database and graph database.

**Why:** fewer services, one backup unit, transactional consistency between
chunks and metadata, simple self-hosting, and enough performance at the v1
envelope with HNSW and GIN indexes.

**Cost:** PostgreSQL shares CPU and memory across transactions, vector indexes,
full-text search and agent checkpoints. HNSW memory grows with chunk count.
Filtered HNSW queries are approximate and can under-return without
oversampling. Graph traversal is iterative SQL, not a native graph engine.

**Revisit when:** chunk count exceeds the validated envelope, filtered vector
recall stays poor after tuning, search load hurts transactional latency, or
multi-hop graph queries become the main workload. Then add a dedicated vector
or search read store behind the retrieval interface, not before.

### 4.2 Modular monolith plus isolated runner and gateway

**Decision:** keep identity, projects, ingestion, retrieval, runs, memory and
reporting in one Python codebase. Run the model gateway and sandbox runner as
separate services.

**Why:** run state, steps, verification and reports are tightly transactional.
A microservice split there adds network failures and distributed transactions
for little benefit. The gateway and runner have distinct trust and hardware
needs, so they justify separate boundaries.

**Cost:** module discipline must be enforced by imports and reviews, or the
monolith becomes tangled. Workers and API share a database schema, so migrations
need compatibility across processes.

**Revisit when:** a module needs independent scaling, a different security
domain, or a separate team release cadence that the monolith blocks. Retrieval
is the most likely next extraction.

### 4.3 Celery for jobs plus LangGraph for durable agent state

**Decision:** Celery runs infrastructure and agent jobs. LangGraph checkpoints
the agent graph. PostgreSQL holds the source of truth; Redis is a broker.

**Why:** Celery fits ingestion, embedding, maintenance and long-running agent
tasks. LangGraph gives explicit state, branching, retries, interrupts and
checkpoint resume. Keeping durable state out of Redis avoids lost work.

**Cost:** two systems can disagree about retries. This is why the design forbids
blind agent redelivery, uses database leases, makes tools idempotent and
reconciles stale work. Graph versioning and checkpoint migrations need care.

**Alternative considered:** splitting each graph node into a Celery task. That
would free worker slots between nodes but adds serialization and scheduling
overhead for little v1 benefit. A dedicated workflow engine was not selected
because LangGraph and Celery are already in the required stack.

### 4.4 Snapshot-scoped copy-on-write index

**Decision:** files, symbols, edges, chunks and vectors belong to one immutable
snapshot. Incremental refresh copies unchanged rows into the new snapshot and
reuses parse facts and vectors by hash.

**Why:** simple queries, immutable evidence, safe pruning and easy
reproducibility. Runs never see an index changing underneath them.

**Cost:** more rows and storage than a fully normalized versioned file store.
Edge resolution runs across the whole snapshot on each refresh. Pruning is
required to bound growth.

**Alternative considered:** a content-addressed index with snapshot membership
and cross-snapshot symbols. It saves storage but makes queries, line mapping,
edge endpoints and pruning much more complex. At the v1 envelope, copy-on-write
is the better trade.

### 4.5 Tree-sitter plus heuristics instead of compiler analysis

**Decision:** use Tree-sitter syntax trees, import resolution and conservative
name heuristics. Attach confidence to every edge.

**Why:** fast, multi-language, tolerant of incomplete code and runnable without
building each project's toolchain. It provides enough structure for retrieval
and investigation.

**Cost:** no type inference, incomplete dynamic call resolution, possible false
edges at low confidence, and no data-flow analysis. Some real dependencies are
missed.

**Alternative considered:** language servers or compiler indexes (LSP, SCIP,
build-server integration). More accurate but heavy, language-specific and often
require a working build environment. A future optional resolver pack could add
LSP facts for Python and TypeScript without changing the edge model.

### 4.6 Hybrid retrieval with approximate vectors and optional rerank

**Decision:** fuse lexical, dense, symbol and graph signals. Use HNSW
approximate vectors, weighted RRF and an optional local reranker.

**Why:** code queries mix identifiers, error text and concepts. No single signal
handles all. RRF needs no score calibration. A reranker can be disabled on slow
hardware.

**Cost:** HNSW recall depends on parameters and filters. Graph expansion can add
noise. Reranking adds latency. Fusion weights need tuning and evaluation.

**Alternative considered:** exact vector scan for every query. It gives exact
nearest neighbors but does not meet search latency or scale targets. Exact scan
is kept only as a small-snapshot fallback.

### 4.7 Deterministic verification policy instead of a model judge

**Decision:** deterministic code computes `verified` from explicit criteria.
Models propose, explain and critique but do not own the label.

**Why:** auditable, reproducible, testable and resistant to model persuasion or
prompt injection. It prevents a model from grading its own patch.

**Cost:** policy cannot capture every nuanced notion of a good fix. It depends
on test coverage and scope rules. New situations need policy updates rather
than a flexible judge.

**Mitigation:** Critic findings are a criterion, human audits measure false
verification, and policy versions are explicit. A model's narrative cannot
upgrade the label but can explain risks below it.

### 4.8 Shared-kernel Docker versus microVM isolation

**Decision:** use hardened, rootless Docker containers on dedicated runner
hosts for v1. Keep runner policy and image interfaces compatible with a future
microVM or user-space kernel backend.

**Why:** Docker is in the required stack, fast enough for interactive test
loops, and well understood. MicroVMs add startup time, memory overhead, image
conversion and operational complexity.

**Cost:** shared-kernel risk. A container escape could reach the runner host.
The dedicated host, no credentials and strict baseline reduce impact but do not
eliminate it. This is why v1 does not position itself as safe for arbitrary
hostile public code at scale.

**Trigger to revisit:** processing untrusted third-party repositories from
unverified sources at scale, enterprise security requirements for hostile-code
analysis, or a sandbox escape finding in audit.

### 4.9 Local models by default, hosted models optional

**Decision:** use local open-weight models through an OpenAI-compatible gateway.
Hosted models require explicit enablement by deployment and organization.

**Why:** code privacy, predictable availability, no mandatory API cost and
self-hosting. It also avoids depending on one vendor.

**Cost:** local models need GPU or CPU capacity, and smaller local models may be
less capable. Operators must evaluate model fit for their hardware. The gateway
adds indirection but centralizes policy, limits and accounting.

**Trigger to revisit:** a team accepts hosted processing for a large quality
gain. The architecture already supports it; the decision stays with the data
owner and is recorded in audit.

### 4.10 Multi-role graph versus single-agent chain

**Decision:** use focused roles with independent Critic and Verifier
explanation, but skip inactive roles and keep loops bounded.

**Why:** separation improves context focus and allows review by a role that did
not write the patch. It keeps each step's tools and output schema narrow.

**Cost:** more model calls, latency and failure points than a single chain.
Agent-to-agent handoffs can drop nuance. The Critic can share blind spots with
the author if both use the same weak model.

**Mitigation:** roles see structured artifacts, not hidden chatter. Inactive
roles are skipped. Budgets cap cost. Evaluation compares role configurations
before adding more agents. Parallel hypothesis agents are not planned until the
gain is measured.

### 4.11 No automatic push or merge in v1

**Decision:** v1 returns a patch and report. It never writes to a remote.

**Why:** limits blast radius and avoids storing write credentials. Review and
application stay with the user.

**Cost:** less "autonomous" end-to-end convenience. Users take one manual step
to open a pull request.

**Trigger to revisit:** a separate publishing design with explicit approval,
scoped write credential, branch protection awareness and audit.

### 4.12 SSE instead of WebSockets

**Decision:** use server-sent events for live run updates and durable event
replay.

**Why:** updates flow one way from server to client. SSE works over ordinary
HTTP, supports reconnect with `Last-Event-ID`, and fits the single-origin proxy.
Writes use normal REST.

**Cost:** long-lived connections consume API resources and need proxy tuning.
Client actions such as approval or cancel use separate REST calls. At very high
concurrent viewer counts, a dedicated event gateway may be needed.

### 4.13 Agent memory with human promotion

**Decision:** store memory in scoped PostgreSQL rows with vector and lexical
retrieval. Agent-proposed memories stay candidates until a human promotes them.

**Why:** prevents silent memory poisoning and low-quality self-reinforcement.
Memory is still useful for conventions, flaky tests and verified lessons.

**Cost:** memory grows slowly and adds reviewer work. The value of memory may be
small until a repository accumulates curated notes.

**Trigger to revisit:** memory ablation shows clear gains and poisoning tests
pass for a low-risk type. Auto-promotion would be a new policy version.

## 5. Open decisions before or during M0

| ID | Decision | Needed by | Recommended default if no decision |
| --- | --- | --- | --- |
| O-01 | License for RepoMind itself. | M0 | Choose an OSI license after legal review; do not claim a license before then. |
| O-02 | Default local reasoning, embedding and rerank models, and their context sizes. | M1 | Run a bake-off on reference profile B; pick models that meet license and quality targets. |
| O-03 | Embedding dimension and halfvec versus float vector. | M1 | 1024-dimensional halfvec; revisit only with measured quality gain. |
| O-04 | Whether beta needs microVM isolation or a separate trust tier. | M4 security review | Dedicated runner hosts for v1; document residual shared-kernel risk. |
| O-05 | Evaluation dataset licensing and storage location for private holdout. | M1 | Permissive licenses only; external protected storage; no customer data. |
| O-06 | Package manager and workspace tool for TypeScript. | M0 | Open-source, lockfile-pinned tooling; no paid build service required. |
| O-07 | Exact retention defaults after beta measurements. | M6 | Use the defaults in [02](02-requirements.md) until storage metrics justify a change. |
| O-08 | Whether to offer GitHub App publishing in M7. | M7 | Off by default; requires separate design and approval flow. |
| O-09 | Kubernetes support level: manifests only or a supported HA reference. | M7 | Manifests and a tested reference, only after M6. |
| O-10 | Organization self-service creation in production. | M1 | Disabled by default; owner invite or bootstrap only. |
| O-11 | Whether hosted model provider credentials can be organization-owned or only deployment-owned. | M6 | Deployment-owned in v1; per-org keys need extra credential storage and egress policy. |

## 6. What would trigger an architecture change

| Signal | Likely change |
| --- | --- |
| Sustained search p95 above target or HNSW memory above database capacity | Extract retrieval read store or add a dedicated vector/search engine. |
| Vector recall collapses under selective snapshot filters | Iterative scans, partitioning by organization or repository, or a per-repository index. |
| More than a handful of in-flight runs need high availability of agent progress | Move graph steps to a more granular durable executor or split queues by tier. |
| Security review requires stronger isolation for public repositories | Add a microVM or gVisor runner profile and a trust-tier placement policy. |
| Multi-repository issues become the main use case | Add a workspace-level snapshot set, cross-repo graph resolution and combined verification. |
| TypeScript or JavaScript fix requests dominate | Prioritize M7 execution adapters and Node sandbox images. |
| False-verified rate stays above target after policy tuning | Narrow verified criteria, add hidden checks, or reduce supported task classes. |
| A hosted-provider requirement conflicts with privacy policy | Keep local default and add policy-controlled provider routing with explicit consent and audit. |

## 7. Risk ownership and review

- The risk register is reviewed at every milestone gate. Each High or Critical
  residual risk has an owner and a linked test, alert or evaluation.
- Controls marked as tests must exist in the security, resilience or evaluation
  suites before the gate claims them.
- An incident involving secret leakage, cross-tenant access, sandbox escape or a
  false `verified` label triggers the incident flow in
  [13 Security](13-execution-security.md), a root-cause report and a new test.
- Targets in this specification are design targets. Where the text says
  "measure", "target" or "beta", it is not a measured result.

## 8. Closing position

RepoMind can be a useful autonomous engineering platform only if users trust its
labels. The architecture therefore puts verification, isolation and honest
failure ahead of maximum autonomy. It will sometimes return no fix, an
unverified proposal or a request for missing information. That is the intended
behavior, not a failure of the product idea.

The main bets are: repository understanding plus executable verification is
more valuable than faster chat suggestions; a compact open-source stack can
deliver that for self-hosted teams; and a bounded multi-role workflow with a
deterministic gate can earn trust where a single model cannot. Each bet is
testable in the milestones, and each has a stated limit.
