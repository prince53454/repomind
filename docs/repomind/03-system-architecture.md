# 03. System Architecture

| Field | Value |
| --- | --- |
| Status | Planned architecture. No component exists. |
| Version | 0.1 |
| Scope | Runtime components, trust boundaries, data flows, consistency and failure behavior |
| Related | [04 Frontend and Backend](04-frontend-backend-architecture.md), [07 Data Model](07-data-model.md), [13 Security](13-execution-security.md), [16 Deployment](16-deployment.md) |

## 1. Architecture goals

1. Keep one source of truth for work state, so a broker or worker restart does
   not lose a run.
2. Keep untrusted execution away from product data, credentials and internal
   services.
3. Make every run reproducible from pinned inputs.
4. Keep v1 small enough to operate: one modular backend, one scheduler, two
   auxiliary services.
5. Scale out workers and runners without changing the domain model.

## 2. System context

```mermaid
flowchart LR
    user["User browser"] -->|"HTTPS, single origin"| proxy["Reverse proxy"]
    proxy -->|"/"| web["Next.js web"]
    proxy -->|"/api/v1 and /auth"| api["FastAPI control plane"]

    git["Git remote over HTTPS"] -->|"fetch by ingestion worker"| worker["Celery workers"]

    api --> pg[("PostgreSQL 16+ with pgvector")]
    api --> redis[("Redis 7+")]
    api --> obj[("Object storage (MinIO or S3-compatible)")]

    redis -->|"queues"| worker
    worker --> pg
    worker --> obj
    worker -->|"internal mTLS"| runner["Sandbox runner"]
    worker -->|"internal HTTP"| gateway["Model gateway"]
    gateway --> local["Local models: vLLM or Ollama"]
    gateway -.->|"disabled by default"| hosted["Optional hosted model API"]

    runner --> obj
    runner --> sandbox["Restricted Docker sandbox containers"]
    sandbox -->|"no network by default"| sandbox

    worker -->|"redacted logs, metrics, traces"| obs["OpenTelemetry collector"]
    api --> obs
    runner --> obs
    gateway --> obs
    obs --> dash["Prometheus, Grafana, Loki, Tempo"]
```

## 3. Container responsibilities

| Container | Runtime | Responsibility | Must not do |
| --- | --- | --- | --- |
| Reverse proxy | Caddy or equivalent | TLS termination, route `/` to web and `/api/v1/*` and `/auth/*` to API, set security headers, disable buffering for SSE. | Contain business logic. |
| Web | Next.js and React, TypeScript | Render the UI, call the public API, show live events, display diffs and graphs. | Access the database, hold model keys or run repository code. |
| API | FastAPI, Python | Authentication, authorization, validation, projects, repositories, runs, search, artifacts, SSE, admin settings. | Execute repository code, call Docker, start sandbox containers. |
| Worker: ingest | Celery prefork worker, Python | Fetch Git sources, inventory and scan files, build snapshot archives, call parser and embedding stages. | Have the Docker socket or broad internet egress. |
| Worker: index | Celery prefork worker, Python | Parse snapshots, build symbols and edges, chunks, embeddings and snapshot finalization. | Serve user requests. |
| Worker: agent | Celery prefork worker, Python | Run the LangGraph workflow, call retrieval and model gateway, request sandbox executions, write events and reports. | Execute repository code locally or write directly to Docker. |
| Worker: maintenance | Celery beat and worker, Python | Retention, lease recovery, reconciliation, reindex scheduling, stale job cleanup. | Run user-triggered model work. |
| Model gateway | FastAPI, Python | Single egress point to model runtimes. Routing, retries, timeouts, structured output validation, token accounting, caching and redaction. | Grant code access. It only sees what callers send. |
| Sandbox runner | Python service and rootless Docker Engine on a dedicated Linux host | Accept signed execution specs, verify policy, start, watch, limit, cancel and clean up sandbox containers. | Read the product database, hold Git credentials, expose a public port or run generated code on the host. |
| Sandbox container | Docker, per execution | Run one base, dependency, reproduction or verification task with no network by default and strict limits. | Reach the internet, control plane, database, Redis or runner Docker socket. |
| PostgreSQL | PostgreSQL with pgvector, pg_trgm and pgcrypto | Product system of record, code index, vectors, full-text search, LangGraph checkpoints, events and audit data. | Run untrusted repository code. |
| Redis | Redis | Celery broker, distributed locks, rate limits, cancellation flags and short-lived cache. | Store the only copy of durable state. |
| Object storage | MinIO or another S3-compatible store | Snapshot archives, diffs, logs, test reports, raw model/tool messages and exports. | Be publicly readable. |
| Observability stack | OpenTelemetry Collector, Prometheus, Grafana, Loki, Tempo | Metrics, traces, dashboards, logs and alerts. | Receive unredacted code or secrets. |

The object store is an addition to the required stack. It keeps large
artifacts out of PostgreSQL and gives sandboxes a narrow data path through
short-lived signed URLs. MinIO is open source and can run inside the same
deployment. An S3-compatible service is optional.

## 4. Trust zones

```mermaid
flowchart TB
    subgraph Z1["Zone 1: public and user edge"]
        browser["Browser"]
    end
    subgraph Z2["Zone 2: edge"]
        proxy["Reverse proxy"]
    end
    subgraph Z3["Zone 3: control plane"]
        web["Web"]
        api["API"]
        workers["Workers"]
        gateway["Model gateway"]
    end
    subgraph Z4["Zone 4: data"]
        pg[("PostgreSQL")]
        redis[("Redis")]
        obj[("Object storage")]
    end
    subgraph Z5["Zone 5: model serving"]
        local["Local models"]
    end
    subgraph Z6["Zone 6: sandbox execution"]
        runner["Runner service"]
        sandbox["Sandbox containers"]
    end

    Z1 --> Z2 --> Z3
    Z3 --> Z4
    Z3 --> Z5
    Z3 -->|"mTLS, execution API"| Z6
    Z6 -->|"short-lived signed URLs"| Z4
    Z6 -.->|"blocked by default"| internet["Internet"]
    Z3 -.->|"Git hosts and optional hosted models"| internet
```

Rules for the zones:

- Only the reverse proxy is exposed to users.
- Data services accept connections only from control-plane networks and from
  runner hosts for specific signed object requests. The sandbox container
  never receives storage credentials.
- Sandbox containers have no route to any other zone. The default Docker
  network mode is `none`.
- The runner service has a private control address protected by mutual TLS.
  It has no route to the public internet and no database credentials.
- Hosted model access is allowed only from the model gateway, only when the
  organization and deployment both enable it.
- Git fetch is the only ingestion egress. It is limited to validated Git hosts
  through a network egress policy.

## 5. Component internals

### 5.1 Control plane modules

The API and workers share Python packages, but they run as separate processes.
Modules have explicit boundaries:

| Module | Owns | Used by |
| --- | --- | --- |
| Identity | Organizations, users, sessions, roles, API keys, OIDC | API |
| Projects and repositories | Projects, repository links, credentials, sync requests | API, workers |
| Snapshots and ingestion | Snapshot state machine, manifests, stage orchestration | API, ingest and index workers |
| Code intelligence | Parsers, symbol graph, dependency resolution, test links | Index worker, retrieval |
| Retrieval | Query planning, lexical and vector search, graph expansion, fusion, rerank, context packing | API, agent worker |
| Runs and workflow | Run state, leases, budgets, LangGraph graphs, agent roles, policy engine | API, agent worker |
| Sandbox client | Execution specs, runner protocol, result parsing, test outcome normalization | Agent worker, maintenance |
| Memory | Memory validation, storage, retrieval, lifecycle | Agent worker, API |
| Artifacts and reporting | Object-storage keys, signed URLs, report generation, exports | API, workers |
| Model gateway client | Typed calls to the gateway, usage capture, fallback handling | Workers, retrieval |
| Operations | Usage records, audit events, retention, reconciliation, health | API, workers |

The API and workers must import only the public interfaces of these modules.
Database tables are owned by one module; other modules read through service
interfaces. This keeps a later service extraction possible without changing
the schema or contracts.

### 5.2 Queue design

| Queue | Work | Concurrency rule |
| --- | --- | --- |
| `ingest.fetch` | Validate and fetch a Git source, inventory files, secret scan, archive upload. | At most one active fetch per repository; global limit set by network and disk capacity. |
| `ingest.index` | Parse, link, chunk, embed and finalize a snapshot. | Parallel by snapshot; embedding calls pass through a global gateway limit. |
| `agent.runs` | Execute or resume one run graph. | One active lease per run. A worker slot is held for the graph lifetime. |
| `agent.resume` | Recover runs with expired leases and pending cancellations. | Low concurrency; driven by the maintenance reconciler. |
| `maintenance` | Retention, cleanup, stale execution cleanup, usage rollups, reindex checks. | Single scheduled instance or lock-protected jobs. |

Celery uses late acknowledgment, one prefetch per process and explicit task
timeouts. Task arguments contain IDs only, never code, prompts, secrets or
large blobs. Each task is idempotent and checks the current database state
before it works.

### 5.3 Durable dispatch without an outbox

The database is the source of truth. The API does this sequence:

1. In one transaction, create or update the domain row and set its state to
   queued, with an idempotency key if the request needs one.
2. After commit, publish a small wake-up task to Redis. The task contains the
   row ID and a version or attempt counter.
3. If the publish fails, the row stays queued. The maintenance reconciler finds
   queued rows older than a short threshold and publishes the wake-up task.

A duplicate wake-up is harmless because workers take a database lease with a
compare-and-set update before doing work. Redis loss delays work until the next
reconcile cycle. It does not lose accepted work.

### 5.4 Run leases and graph checkpoints

A run has a lease: `locked_by`, `lease_expires_at` and `heartbeat_at`. The
agent worker renews the lease every 15 seconds while it works. A lease lasts 90
seconds. Only the lease holder may append steps or change run state.

LangGraph writes a checkpoint to PostgreSQL after each node. On worker loss:

1. The lease expires.
2. The reconciler moves the run to a recoverable queued state and publishes a
   resume task.
3. A new worker takes the lease and resumes from the last checkpoint.

Resume reuses saved outputs of completed nodes. An interrupted node may run
again. Side-effecting tools take idempotency keys:

- Sandbox execution IDs prevent duplicate containers.
- Event appends use a step attempt and sequence key.
- Patch and artifact writes use deterministic keys per attempt.

A replay that re-invokes completed model nodes is a new attempt with a new
checkpoint lineage. It must be labeled as a replay in the UI and audit log.

### 5.5 Event delivery

1. Workers append state changes to `run_events` in the same transaction as the
   related state update where possible. Each event has a per-run sequence.
2. After commit, the worker sends a PostgreSQL `NOTIFY` with the run ID as
   wake-up payload. The notification carries no content.
3. The API SSE endpoint listens for the wake-up, reads all events after the
   client's last sequence from `run_events`, sends them in order, then waits
   again. A two-second fallback poll covers missed notifications.
4. The event ID is the per-run sequence. A reconnect uses `Last-Event-ID` or
   `after_seq`. Replaying is idempotent for clients.

The event log is durable and separate from ephemeral progress. Model token
deltas are not streamed in v1. Clients see step starts, results, evidence,
patch creation, execution updates, verification updates and completion.

### 5.6 Search execution

Search runs inside the API process, not through Celery:

1. Load snapshot metadata and verify it is ready and organization-scoped.
2. Build query terms and optional filters.
3. For hybrid mode, request a query embedding and optional rerank from the
   model gateway. Lexical search does not wait for this call if the gateway
   circuit is open.
4. Query PostgreSQL lexical, vector and graph candidates.
5. Fuse ranks, deduplicate by file and symbol, rerank, expand parent context and
   enforce the response limit.
6. Return results with match reasons.

The same retrieval package runs inside agent workers with a larger candidate
budget and context assembly. Details are in [11 Hybrid Retrieval](11-hybrid-retrieval.md).

## 6. Key data flows

### 6.1 Ingestion flow

```mermaid
sequenceDiagram
    autonumber
    participant UI
    participant API
    participant DB as PostgreSQL
    participant Q as Redis queue
    participant IW as Ingest worker
    participant RW as Index worker
    participant OBJ as Object storage
    participant MG as Model gateway
    participant GIT as Git remote

    UI->>API: POST sync (repository, ref)
    API->>DB: create snapshot (pending) and ingestion job
    API->>Q: enqueue ingest.fetch(snapshot_id)
    Q->>IW: task
    IW->>DB: lease snapshot
    IW->>GIT: hardened HTTPS fetch
    IW->>IW: inventory, limits, secret scan
    IW->>OBJ: upload archive and manifest
    IW->>DB: mark fetched, enqueue ingest.index
    Q->>RW: task
    RW->>DB: parse, symbols, edges, chunks
    RW->>MG: batch embeddings
    MG-->>RW: vectors and usage
    RW->>DB: finalize snapshot as ready, latest pointer
    RW->>DB: append events, notify
    API-->>UI: SSE progress and ready status
```

The full design, including incremental reuse and safety controls, is in
[09 Repository Ingestion](09-repository-ingestion.md). Index rows are
snapshot-scoped. On incremental refresh, unchanged files copy their parse and
chunk records into the new snapshot and reuse stored vectors by content hash.
Import resolution and edge building run across the new snapshot so the graph is
always consistent.

### 6.2 Fix run flow

```mermaid
sequenceDiagram
    autonumber
    participant UI
    participant API
    participant DB as PostgreSQL
    participant Q as Redis queue
    participant AW as Agent worker
    participant MG as Model gateway
    participant RUN as Sandbox runner
    participant SB as Sandbox container
    participant OBJ as Object storage

    UI->>API: POST runs (mode=fix, snapshot, problem)
    API->>DB: create run (queued), pin versions
    API->>Q: enqueue agent.runs(run_id)
    Q->>AW: task
    AW->>DB: take lease, load run and checkpoint
    AW->>AW: triage, analyze, investigate (LangGraph)
    AW->>MG: model calls with assembled context
    MG-->>AW: structured outputs and usage
    AW->>DB: create execution row (base)
    AW->>OBJ: create scoped signed URLs
    AW->>RUN: POST /v1/executions
    RUN->>OBJ: fetch archive and overlays (signed URLs)
    RUN->>SB: start container with local workspace only
    SB-->>RUN: logs, JUnit and result bundle in workspace
    RUN->>OBJ: upload capped, redacted outputs
    RUN-->>AW: result summary and artifacts
    AW->>DB: save execution, test results, events
    AW->>AW: plan, patch, tests (bounded loop)
    AW->>RUN: patched verification execution
    RUN-->>AW: patched outcomes
    AW->>AW: Critic review, deterministic policy, report
    AW->>DB: final outcome, report, events
    API-->>UI: SSE completion
    UI->>API: GET report, diff, artifacts
```

### 6.3 Artifact path

Large data does not move through API JSON or Redis:

- Agents reference artifacts by ID in state. The state stores summaries and
  evidence references, not file contents or full logs.
- Object keys use `org/{org_id}/run/{run_id}/...` or
  `org/{org_id}/snapshot/{snapshot_id}/...`. Keys are random and unguessable,
  but authorization never depends on key secrecy.
- The API streams artifacts after an organization and permission check.
- The worker creates short-lived signed URLs limited to one execution prefix.
  The runner, outside the sandbox, downloads the inputs into a per-execution
  workspace and uploads outputs after the container exits. A sandbox never
  gets a network route, a storage credential or a signed URL.
- Artifact sizes, content types and hashes are recorded. Downloads use
  `Content-Disposition: attachment` and a restrictive content security policy so
  uploaded HTML or logs cannot execute in the app origin.

### 6.4 Dependency installation flow

Verification runs offline. If a repository cannot run because a dependency is
missing from the curated cache:

1. The execution ends as a dependency failure, not a test failure.
2. If policy allows, the run requests an `install_dependencies` approval that
   names ecosystems, package manager, lockfile hash and registries.
3. After approval, a separate builder container starts with a proxy-only
   network. It can reach only the approved package registries. It cannot reach
   the control plane, data stores or general internet.
4. The builder installs from lockfiles into a new cache volume. Install scripts
   stay disabled unless the policy explicitly enables them after approval.
5. Verification runs again in a fresh offline container that mounts the new
   cache read-only.

This flow is specified in detail in [13 Execution Security](13-execution-security.md).

## 7. Consistency and correctness rules

| Concern | Rule |
| --- | --- |
| Snapshot readiness | Only a `ready` snapshot is visible to search and run creation. Switching the latest pointer and marking ready happen in one transaction. |
| Run state | State changes use conditional updates on the current state and lease owner. Invalid transitions fail closed. |
| Verification label | The policy engine computes the label from immutable execution and test-result rows. Agent text cannot set it. |
| Events | Sequence numbers are assigned inside the transaction that changes state. Clients deduplicate by `(run_id, seq)`. |
| Steps | A step attempt is unique by `(run_id, seq, attempt)`. Completed step outputs are reused on resume. |
| Deletion | Deleting a repository or project is a state change first. Purge is asynchronous and removes artifacts, index rows and memories in dependency order. |
| Secrets | Secrets never enter logs, events, prompts, snapshots, chunks, embeddings or reports. Redaction runs before persistence and before egress. |

## 8. Failure modes and degradation

| Failure | Behavior |
| --- | --- |
| Redis unavailable | Existing work continues. New wake-ups wait. Reconciler publishes queued work after Redis returns. No accepted run is lost. |
| Worker crash | Lease expires; run resumes from the last checkpoint. Interrupted node may repeat; idempotency keys prevent duplicate execution. |
| Sandbox runner crash | Its containers stop. The execution is marked `infrastructure_error`. The run may retry with a new execution ID if budget allows. |
| Sandbox hangs | Runner enforces wall time, then kills the container and records `timed_out`. |
| Model gateway unavailable | Runs pause or fail with a clear infrastructure error after retry policy. Search falls back to lexical mode. Completed checkpoints are kept. |
| Local model returns malformed output | The gateway validates against the schema and retries a limited number of times. Then the step fails with a validation error and the run reports it. |
| Embedding model changed or missing | Snapshot index is tied to its embedding model. New queries against a snapshot without matching vectors fall back to lexical and report degraded mode. Reindex creates a new snapshot. |
| PostgreSQL unavailable | API and workers fail readiness and stop accepting writes. No fallback write path exists. |
| Object storage unavailable | Ingestion and sandbox execution pause; API reads unrelated metadata. No partial artifact is treated as complete. |
| Git host rejects authentication | Sync fails with a safe error code and no token content. Previous snapshot stays active. |
| Run exceeds budget | Graph stops at the next safe boundary, kills active executions, saves partial findings and ends with the best truthful outcome or `failed`/`cancelled`. |

## 9. Scaling model

| Dimension | Approach |
| --- | --- |
| API | Stateless replicas behind the reverse proxy. SSE connections are bounded per replica; use sticky sessions only if required by the proxy for long-lived streams, or route streams directly to API replicas. |
| Ingestion | Scale ingest workers for clone and scan work, index workers for parse and embed work. Limit clones per host by disk and network. |
| Agents | Scale agent workers by CPU, memory and model capacity. One worker process handles one run at a time to keep checkpoint and cancellation behavior simple. |
| Models | Scale model gateway replicas. GPU model serving is sized by token throughput and context length. The gateway applies global concurrency and queue limits. |
| Sandboxes | Add dedicated runner hosts. Each runner advertises capacity and labels. Placement is by organization policy and image availability. |
| PostgreSQL | Vertical scaling first. Read replicas may serve search or history reads later, but writes and verification state stay on the primary. pgvector memory grows with chunk count. |
| Object storage | Independent scaling. Lifecycle rules mirror database retention. |

v1 is a single-primary PostgreSQL design. Horizontal sharding by organization
is a future option, not part of v1.

## 10. Architectural boundaries and future extraction

These boundaries are designed so they can become separate services without a
data model rewrite:

- **Model gateway** is already a service. It isolates provider credentials and
  GPU-facing traffic.
- **Sandbox runner** is already a service on a separate host. It isolates the
  Docker daemon and untrusted execution.
- **Retrieval** could become a service if cross-replica embedding calls or
  dedicated search scaling require it. Its interface is a query plan in and a
  ranked, cited context set out.
- **Workers** could split ingest and agent pools further. They already
  communicate through database state, not in-process calls.

A microservice split of identity, projects or runs is not planned. The
transactional coupling between run state, steps, verification and reports is
high, and splitting those tables would add distributed consistency problems
without a current scaling need.

## 11. Technology roles

| Technology | Role | Constraint |
| --- | --- | --- |
| Next.js, React, TypeScript | Web UI | No direct data-store access; generated API client. |
| Python, FastAPI | Public API, internal model gateway and runner service | Async I/O for API and gateway; typed schemas. |
| LangGraph | Durable agent state machine and checkpoints | Graph version pinned per run; bounded loops. |
| Celery | Background jobs and scheduled maintenance | Database is source of truth; IDs only in messages. |
| PostgreSQL, pgvector | Product data, graph, full-text search, vectors, checkpoints | pgvector HNSW memory must be sized. |
| Redis | Broker, cache, rate limits, cancellation flags, locks | Never the sole record of accepted work. |
| Tree-sitter | Syntax parsing | Syntax only; semantic links need resolution and carry confidence. |
| Docker | Sandbox isolation | Shared-kernel limits are documented; runner host is dedicated. |
| Pytest | Test execution in Python sandboxes | Trusted harness outside the repository. |

## 12. Related decisions

Trade-offs and rejected alternatives are recorded in
[19 Risks, Limits and Trade-offs](19-risks-limitations-tradeoffs.md). The main
ones are:

- One PostgreSQL database for relational, lexical and vector data instead of a
  separate search cluster and vector database.
- Durable agent graphs with checkpointing instead of stateless prompt chains.
- Shared-kernel Docker isolation instead of microVMs for v1.
- A modular monolith instead of a microservice fleet.
- Snapshot-scoped index rows with copy-on-write instead of a fully normalized
  versioned file store.
