# 04. Frontend and Backend Architecture

| Field | Value |
| --- | --- |
| Status | Planned architecture. No application code exists. |
| Version | 0.1 |
| Stack | Next.js, React, TypeScript; Python, FastAPI, LangGraph, Celery, SQLAlchemy, Pydantic |
| Related | [03 System Architecture](03-system-architecture.md), [08 API](08-api-specification.md), [17 Folder Structure](17-folder-structure.md) |

## 1. Frontend architecture

### 1.1 Runtime shape

The web app is a Next.js App Router application written in TypeScript. The
reverse proxy serves it at `/` and sends `/api/v1/*` and `/auth/*` to the
FastAPI service. The browser sees one origin.

Rules:

- The browser talks only to the public API. It never connects to PostgreSQL,
  Redis, object storage, the model gateway or the sandbox runner.
- Authentication uses an HTTP-only session cookie. JavaScript never reads a
  session token or stores a secret in local storage.
- State-changing requests carry a CSRF token from a readable cookie or response
  field and send it in a request header. The API checks both values.
- Next.js Server Components render the page shell and static structure. Live
  or user-specific data is loaded through the generated API client so
  authorization and caching stay in one place.
- Server-Side Rendering must not call internal-only endpoints and must not
  bypass API authorization by forwarding a service token.

### 1.2 Rendering and data rules

| Layer | Choice | Rule |
| --- | --- | --- |
| Server state | TanStack Query | Owns API data, caching, retries and invalidation. Retry reads only. Never retry mutations automatically without an idempotency key. |
| Live run data | EventSource plus query cache updates | Append events in sequence order. Refetch the run when a terminal event arrives. Reconnect with `Last-Event-ID`. |
| Form state | React Hook Form with Zod schemas | Client validation mirrors API constraints. The API remains authoritative. |
| URL state | Search parameters | Search query, filters, selected file, run tab and graph depth are shareable and back-button safe. |
| Local UI state | Component state | Use a global client store only if a measured need appears. |
| API types | Generated TypeScript client from OpenAPI 3.1 | No hand-written duplicate response types. |
| UI primitives | Radix UI primitives with shadcn/ui patterns and Tailwind CSS | Accessible keyboard and focus behavior comes from primitives. |
| Code and diff display | Monaco Editor in read-only mode | Lazy-loaded. No code execution. No editable snapshots. |
| Graphs | React Flow for dependency exploration | Depth-limited API requests only. Must have an accessible table alternative. |
| Markdown | Sanitized renderer with raw HTML disabled | Reports are untrusted model output and must not inject HTML or scripts. |

Library choices above are provisional. Each must pass the open-source license
check and be pinned during M1.

### 1.3 Route map

| Route | Purpose | Main data |
| --- | --- | --- |
| `/sign-in` | Local sign-in or OIDC redirect | Auth configuration |
| `/projects` | Project list and create action | Projects |
| `/projects/[projectId]` | Project home: repositories, latest snapshot, recent runs | Project, repositories, snapshots, runs |
| `/projects/[projectId]/repositories/new` | Connect a repository | Credential list, repository form |
| `/projects/[projectId]/index` | Indexing progress, snapshot report, skipped files | Snapshots, ingestion stages, manifest summary |
| `/projects/[projectId]/code` | Search, file tree, symbol and graph exploration | Search, files, symbols, graph |
| `/projects/[projectId]/runs/new` | Start an investigate or fix run | Snapshots, run form, budget defaults |
| `/runs/[runId]` | Live timeline, evidence, diff, verification, report | Run, events, steps, patches, executions, report |
| `/settings/organization` | Organization profile and retention display | Organization, settings |
| `/settings/members` | Members, roles, invitations | Memberships |
| `/settings/credentials` | Git credentials, write-only create and rotate | Credentials metadata |
| `/settings/models` | Model endpoints, role routing, hosted model policy | Model configuration, health |
| `/settings/memories` | Browse, retire and delete memories | Memory items |
| `/settings/usage` | Usage and configured cost estimates | Usage rollups |
| `/settings/audit` | Audit log search and export | Audit events |

Route guards in the web layer improve navigation only. Every API call is
authorized on the server.

### 1.4 Main screens

**Project and code explorer**

- Shows repository sync state, active snapshot, commit SHA, size, language mix
  and index health.
- Search bar supports lexical, semantic and hybrid modes with filters. Result
  cards show path, line range, symbol, snippet, match reason and links to open
  the file or graph.
- The graph view starts from a file or symbol. It requests one hop at a time,
  shows edge type and confidence, and warns when a node limit is reached.
- A "Use as run context" action stores the selected file or symbol IDs in the
  new-run form. It does not copy code into the URL.

**Run detail**

| Area | Content |
| --- | --- |
| Header | Title, mode, pinned snapshot and commit, status, final outcome, budget use, cancel or rerun actions. |
| Timeline | Step sequence with role, duration, model, retry count and expandable summaries. Events arrive live and replay in order after reconnect. |
| Evidence and hypotheses | Hypothesis status with supporting and opposing evidence. A rejected hypothesis stays visible with its reason. |
| Plan | Intended behavior change, affected files, non-goals and verification plan. |
| Diff | Read-only unified diff, changed files, protected-file warnings and download. A patch appears only after it passed schema validation. |
| Tests and verification | Base and patched runs, test identities, fail-to-pass results, regression comparisons and each criterion. |
| Report | Final structured report and Markdown export. Before completion the screen must not display `verified`. |
| Approvals | Pending request with scope, reason and expiry. Approve or reject actions require the correct role. |

When a run is active, the outcome area shows `pending`. The UI displays
`verified` only when the run is terminal and the API returns that outcome. A
client must never infer verification from test rows or model text.

**Skipped and failed states**

- Every page has loading, empty and error states.
- API errors show the safe message, request ID and next action. Stack traces and
  raw model output are not shown.
- Ingestion failures list the failing stage and whether the previous snapshot
  remains active.
- A run with `needs_info` shows the missing information as a checklist.

### 1.5 Accessibility and visual rules

- Target WCAG 2.2 AA for the core journeys: sign-in, project setup, search,
  starting a run, reading a run and approving a step.
- Use semantic landmarks, visible focus, keyboard-operable dialogs and tabs,
  and labelled form controls.
- Announce run status and outcome changes through a polite live region. Do not
  announce every log line.
- Never use color alone for edge confidence, hypotheses status or test results.
- Code, diff and logs use accessible contrast themes and support zoom to 200%.
- Graph screens include a table view with the same nodes and edges.
- Long lists, logs and event timelines use virtualization with stable focus.

### 1.6 Frontend security rules

- Render all reports, issue text and code excerpts as untrusted text.
  Disable raw HTML in Markdown.
- Set a strict Content Security Policy at the reverse proxy. Allow model and
  storage origins only when a deployment explicitly configures them.
- Do not put tokens, signed URLs or credentials in URLs, logs, analytics or
  browser storage. Signed artifact URLs are handled server-side or short-lived
  and single-use.
- Downloads go through the authenticated API with an attachment disposition.
- External links open with `noopener` and display their destination.
- Keep dependency count small and run software composition analysis in CI.

### 1.7 Frontend checks

- Unit and component tests with an open-source runner such as Vitest and React
  Testing Library.
- Type checking and linting in CI.
- Contract checks: generated client compiles against the current OpenAPI file;
  breaking changes fail CI.
- End-to-end checks with Playwright cover the M6 acceptance journeys, including
  SSE reconnect, approval expiry and error displays.
- Automated accessibility checks supplement, but do not replace, a manual
  keyboard review.

## 2. Backend architecture

### 2.1 Process layout

| Process | Framework | Scaling unit | Notes |
| --- | --- | --- | --- |
| Public API | FastAPI, async | Stateless replica | Serves REST, auth and SSE. |
| Ingest and index workers | Celery prefork | Queue and worker count | Separate queues for fetch and index work. |
| Agent workers | Celery prefork | One run per process slot | Runs LangGraph graphs. Holds a run lease. |
| Maintenance worker | Celery beat and worker | One active instance | Reconciliation, retention and cleanup. |
| Model gateway | FastAPI, async | Stateless replica | Sole model egress and usage capture point. |
| Sandbox runner | FastAPI service on Docker host | One per runner host | Internal mTLS only. |

The API, workers and shared packages form a modular monolith. The model gateway
and sandbox runner are separate services because they have different trust
boundaries and scaling needs.

### 2.2 Module boundaries

Each module owns its tables, services, schemas and policy checks.

```text
API routers  ->  application services  ->  domain rules  ->  repositories  ->  PostgreSQL
                        |
                        +--> module interfaces for other modules
                        +--> queue publisher after commit
                        +--> object storage client
                        +--> model gateway client
                        +--> sandbox runner client
```

Rules:

- API routers validate HTTP input, check authentication and call one
  application service. They contain no SQL and no business rules.
- Application services own the transaction boundary for one use case.
- Domain policy functions are pure where possible, so they can be unit-tested
  without a database. Verification labeling and patch validation are examples.
- Repositories are the only code allowed to query a module's tables directly.
- A module may call another module's public service interface. It must not join
  another module's tables silently. Read models for list screens may use SQL
  views owned by the read side and reviewed by the table owners.
- Cross-module side effects happen through durable state plus events, not a
  chain of in-process calls.

### 2.3 Request lifecycle

1. The reverse proxy forwards the request with a request ID and trace context.
2. Middleware validates size limits and parses the session, API key or OIDC
   identity. It binds request ID, actor, organization and trace ID to context.
3. For cookie-authenticated mutations, middleware checks the CSRF token. For
   rate-limited routes, a Redis token bucket is checked by actor and route.
4. A permission dependency checks the required role or scope on the target
   organization. Resource lookups always include `org_id` to prevent
   cross-tenant access.
5. The router validates the body and query with Pydantic schemas. Unknown fields
   are rejected.
6. The application service runs in one database transaction. It sets the tenant
   context for row-level security, writes the state change and appends audit
   or outbox-style state as needed.
7. After commit, it publishes a wake-up task to Redis if background work is
   needed. A publish failure is logged and left to the reconciler.
8. The response uses the standard envelope or error format. A request ID is
   always returned.

Idempotent create endpoints store the idempotency key with a hash of the
request body and the resulting resource ID. A repeated key with a different
body returns a conflict.

### 2.4 Database access and tenancy

- Use SQLAlchemy 2 style with async sessions and asyncpg in the API and gateway
  clients. Celery tasks use a synchronous entrypoint that runs one event loop
  and closes its database and HTTP pools at exit.
- Every tenant table has `org_id`. Application queries include it. PostgreSQL
  row-level security adds a second layer for application roles.
- Workers set the tenant context from the run, snapshot or job row they lease.
  They do not accept a tenant ID from a task payload.
- Every migration uses expand-contract: add nullable or defaulted columns and
  new tables first, deploy code that writes both shapes when needed, backfill
  in batches, switch reads, then remove old fields in a later release. No
  destructive migration runs automatically at startup.
- Seed data and demo content are separate from production migrations.
- Pool sizes are set per process. The sum of all pools must stay below the
  PostgreSQL connection limit with headroom for migrations and maintenance.

### 2.5 Transactions and locks

| Operation | Transaction rule |
| --- | --- |
| Create run | Insert run with pin fields and first event in one transaction. |
| Take run lease | Conditional update where state is queued or lease is expired. Exactly one worker wins. |
| Finalize snapshot | Mark snapshot ready and move the repository's latest pointer in one transaction. |
| Append step result | Require matching lease owner, then insert step output, events and usage together. |
| Set verification label | Called by the policy engine after all evidence rows are committed. Invalid transitions are rejected. |
| Cancel run | Set the cancellation request atomically. The worker or reconciler handles the rest. |

Long operations never hold a database transaction open. Parsing, model calls
and sandbox execution happen between short transactions, with stage results
written on completion.

### 2.6 Background job rules

- Celery messages contain IDs and attempt numbers only.
- Tasks use late acknowledgment and prefetch one. A worker crash returns the
  task, but correctness does not depend on the broker redelivery.
- Infrastructure errors retry with exponential backoff and jitter, up to three
  attempts. Validation and policy errors do not retry.
- Before a task acts, it checks that the target row is still in a state that
  needs the work. Stale tasks exit without side effects.
- A task that cannot finish records a safe error code and message on its domain
  row. The task does not disappear into a broker-only failure state.
- Agent runs are resumed by the reconciler, not by blind Celery redelivery.
  This avoids two workers running the same graph when a task is redelivered
  before its lease expires.
- Scheduled jobs use a lock so that two schedulers cannot run retention or
  reconciliation at the same time.

### 2.7 Model gateway

The model gateway is an internal FastAPI service. Workers and the API call it
with a service identity on the private network. It exposes three internal
capability groups:

| Capability | Input | Output |
| --- | --- | --- |
| Generate | Role, model profile, messages, optional response schema, limits, trace context | Parsed structured output, raw text reference, usage, model and prompt metadata |
| Embed | Texts, model key, dimensions | Vectors, usage, model key |
| Rerank | Query, candidate texts, model key | Scores and usage |

Responsibilities:

- Provider adapters for local OpenAI-compatible runtimes (vLLM, Ollama) and
  optional hosted OpenAI-compatible APIs. One adapter may cover several
  providers if the wire protocol matches.
- Routing by model profile (`fast`, `balanced`, `reasoning`,
  `embedding`, `rerank`) to a configured endpoint, with explicit fallback.
- Per-model concurrency limits, queue wait limits, timeouts and circuit
  breakers. GPU capacity is protected here, not by each caller.
- JSON Schema validation for structured outputs. Invalid output gets at most
  two repair attempts before the call fails.
- Token counting with the model tokenizer when available, and conservative
  estimation otherwise. Usage is returned to the caller and recorded with the
  step.
- Caching: deterministic embedding cache scoped to organization and model;
  optional generation cache only for explicitly idempotent, low-temperature
  helper calls and never across organizations. Secrets are not cached.
- Redaction and policy checks before egress. If the organization or deployment
  does not allow hosted models, the gateway rejects hosted routes even if a
  caller asks for them.

The gateway does not retrieve code, format prompts, choose evidence or write
product tables. Those stay in the shared retrieval and agent packages.

### 2.8 Sandbox runner interface

The runner exposes an internal mTLS API on a private address:

| Operation | Purpose |
| --- | --- |
| `POST /v1/executions` | Submit an execution spec. Idempotent by execution ID. |
| `GET /v1/executions/{execution_id}` | Return state and result summary when finished. |
| `POST /v1/executions/{execution_id}/cancel` | Request container termination. Idempotent. |
| `GET /health/live`, `GET /health/ready` | Runner health and capacity state. |

An execution spec contains:

- Execution ID, organization ID, run ID and step ID for tracing.
- Sandbox image digest and policy profile ID.
- Snapshot archive URL, patch overlay URL and test overlay URL. Each URL is
  short-lived and read-only.
- Test plan: framework adapter, selected test identifiers or paths, timeout,
  repeat count and output limits. It never contains arbitrary shell text.
- Result upload URLs for logs, JUnit XML and a result bundle.
- Resource limits: CPU, memory, PID count, disk, wall time and output cap.
- Network mode: `none` for verification by default, or an approved
  dependency-builder profile.

The runner downloads the inputs itself, outside the container. Signed URLs,
storage credentials and network routes never enter the sandbox.

The runner validates the spec against its own policy, starts the container,
monitors limits, enforces cancellation and cleans up. It returns only a
summary and artifact references. It never accepts a database connection string
or storage credentials. The full control set is in
[13 Execution Security](13-execution-security.md).

### 2.9 Error model

| Error class | HTTP status | Behavior |
| --- | --- | --- |
| Validation | 400 or 422 | Field-level details. No retry. |
| Authentication | 401 | Session or key invalid or expired. |
| Authorization | 403 | Authenticated but not permitted. Never reveal whether a hidden resource exists. |
| Not found | 404 | Resource absent or outside the caller's organization. |
| Conflict | 409 | Duplicate active sync, stale state, idempotency key with different body. |
| Budget or limit | 429 | Rate limit or concurrency cap, with `Retry-After` when known. |
| Dependency unavailable | 503 | Database, model gateway, runner or object store unavailable. |
| Internal | 500 | Generic safe message and request ID. Detailed cause only in redacted logs. |

Errors use the problem-details shape in [08 API](08-api-specification.md).
Internal error codes are stable strings for client handling and tests. Human
messages can change.

### 2.10 Configuration and secrets

- Settings load from environment variables and optional secret files, then are
  validated at startup. A process fails fast on missing required settings.
- Repository credentials and provider API keys are encrypted with envelope
  encryption. The master key comes from the environment or an external secret
  manager, never from the database.
- API keys are stored as keyed hashes, not reversible ciphertext.
- Logging configuration must redact known secret fields and patterns. Tests
  inject canary secrets through every input path and assert they never appear
  in logs, events, prompts, artifacts or reports.
- Startup checks verify schema version compatibility. The API refuses to serve
  requests against a database schema newer or older than its supported range.

### 2.11 Backend quality checks

- Static checks: Ruff and a type checker in strict mode for Python, ESLint and
  TypeScript strict mode for web.
- Unit tests for pure domain rules: state machines, verification policy, patch
  validation, budget enforcement and retrieval fusion.
- Integration tests with real PostgreSQL with pgvector, Redis, MinIO and a real
  sandbox runner on Docker. Model calls use a deterministic fake gateway in
  most tests and a real local model in evaluation jobs.
- Contract tests: OpenAPI schema checks, generated client compilation,
  migration upgrade from the previous release and JSON Schema validation for
  agent outputs.
- Security tests: SSRF, path traversal, cross-tenant access, prompt injection
  canaries, secret leakage and sandbox policy conformance.
- Every test that touches queued work asserts recovery after a worker or Redis
  restart, not only the happy path.
