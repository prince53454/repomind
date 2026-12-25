# 17. Project Folder Structure

| Field | Value |
| --- | --- |
| Status | Planned structure. Only `README.md` and `docs/repomind/*.md` exist today. |
| Version | 0.1 |
| Repository type | Monorepo with Python, TypeScript and container assets |
| Related | [04 Frontend and Backend](04-frontend-backend-architecture.md), [16 Deployment](16-deployment.md) |

## 1. Layout rules

1. Applications, deployable services, shared packages, configuration,
   infrastructure and tests are separated at the top level.
2. API handlers stay in `apps/api`. Domain logic and data access live in
   reusable Python packages. Workers are thin Celery entry points.
3. The model gateway and sandbox runner are independent services. The sandbox
   runner must not depend on product database packages.
4. Web features live in `apps/web/src/features`. Shared UI and the generated API
   client live in `packages/ts`.
5. Prompts, model profiles, policy bundles and schemas are versioned in
   `configs`, not pasted into Python modules or the database.
6. Tests that need more than one service or run against real infrastructure live
   in the top-level `tests` tree. Evaluation datasets, harness and reports live
   in `evals`.
7. Generated files, secrets, customer repositories, dataset checkouts and
   runtime artifacts never enter Git.

## 2. Top-level tree

```text
repomind/
├── README.md                              # exists
├── LICENSE                                # planned; license is an open decision
├── CONTRIBUTING.md                        # planned
├── SECURITY.md                            # planned
├── .editorconfig
├── .gitignore
├── .env.example                           # names only, no real secrets
├── Makefile                               # planned developer entry points
├── compose.yaml                           # planned control-plane and dev stack
├── compose.runner.yaml                    # planned dedicated runner host stack
├── docs/
│   ├── adr/                               # planned architecture decision records
│   └── repomind/                          # exists: this specification
│       ├── README.md
│       ├── 01-product-requirements.md
│       ├── 02-requirements.md
│       ├── 03-system-architecture.md
│       ├── 04-frontend-backend-architecture.md
│       ├── 05-ai-architecture.md
│       ├── 06-multi-agent-orchestration.md
│       ├── 07-data-model.md
│       ├── 08-api-specification.md
│       ├── 09-repository-ingestion.md
│       ├── 10-parsing-and-dependency-analysis.md
│       ├── 11-hybrid-retrieval.md
│       ├── 12-agent-memory.md
│       ├── 13-execution-security.md
│       ├── 14-testing-and-evaluation.md
│       ├── 15-monitoring-and-observability.md
│       ├── 16-deployment.md
│       ├── 17-folder-structure.md
│       ├── 18-milestones-and-acceptance.md
│       └── 19-risks-limitations-tradeoffs.md
├── apps/
│   ├── web/
│   ├── api/
│   └── workers/
├── services/
│   ├── model-gateway/
│   └── sandbox-runner/
├── packages/
│   ├── python/
│   └── ts/
├── configs/
│   ├── prompts/
│   ├── models/
│   ├── policies/
│   └── schemas/
├── sandbox-images/
│   ├── python-pytest/
│   ├── node-test/                         # later milestone, not v1
│   └── shared/
├── infra/
│   ├── compose/
│   ├── runner/
│   ├── kubernetes/                        # optional M7
│   ├── observability/
│   └── backup/
├── tests/
│   ├── integration/
│   ├── e2e/
│   ├── security/
│   ├── performance/
│   ├── resilience/
│   └── fixtures/
├── evals/
│   ├── datasets/                          # manifests and metadata; large data external
│   ├── harness/
│   └── reports/
├── scripts/
│   ├── dev/
│   ├── ci/
│   └── operator/
└── .github/
    └── workflows/                         # CI pipeline files
```

Items marked "planned" do not exist yet. Names and locations in this tree are
the target for M0.

## 3. Web application

```text
apps/web/
├── src/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx
│   │   ├── (auth)/
│   │   │   └── sign-in/page.tsx
│   │   ├── (app)/
│   │   │   ├── projects/
│   │   │   │   ├── page.tsx
│   │   │   │   ├── [projectId]/page.tsx
│   │   │   │   ├── [projectId]/code/page.tsx
│   │   │   │   ├── [projectId]/index/page.tsx
│   │   │   │   └── [projectId]/runs/new/page.tsx
│   │   │   ├── runs/[runId]/page.tsx
│   │   │   └── settings/
│   │   │       ├── organization/page.tsx
│   │   │       ├── members/page.tsx
│   │   │       ├── credentials/page.tsx
│   │   │       ├── models/page.tsx
│   │   │       ├── memories/page.tsx
│   │   │       ├── usage/page.tsx
│   │   │       └── audit/page.tsx
│   │   ├── error.tsx
│   │   └── not-found.tsx
│   ├── components/
│   │   ├── ui/                            # design-system primitives
│   │   └── layout/                        # shell, navigation, org switcher
│   ├── features/
│   │   ├── auth/
│   │   ├── projects/
│   │   ├── repositories/
│   │   ├── ingestion/
│   │   ├── search/
│   │   ├── graph/
│   │   ├── runs/
│   │   ├── timeline/
│   │   ├── evidence/
│   │   ├── diff/
│   │   ├── verification/
│   │   ├── approvals/
│   │   ├── reports/
│   │   ├── memories/
│   │   └── settings/
│   ├── lib/
│   │   ├── api/                           # client wrapper and query keys
│   │   ├── events/                        # SSE client and reducers
│   │   ├── auth/                          # session and CSRF helpers
│   │   └── format/                        # safe display formatters
│   ├── styles/
│   └── test/
├── public/
├── tests/                                 # browser-level tests
├── next.config.ts
├── tsconfig.json
├── package.json
└── README.md
```

Each feature folder owns its components, hooks, schemas and tests. A feature
must not import another feature's internal components directly; shared pieces
move to `components` or `lib`. `lib/api` uses the generated client from
`packages/ts/api-client`.

## 4. API application

```text
apps/api/
├── repomind_api/
│   ├── main.py                            # app factory, middleware, routers
│   ├── routers/
│   │   ├── auth.py
│   │   ├── organizations.py
│   │   ├── members.py
│   │   ├── credentials.py
│   │   ├── api_keys.py
│   │   ├── projects.py
│   │   ├── repositories.py
│   │   ├── snapshots.py
│   │   ├── search.py
│   │   ├── graph.py
│   │   ├── runs.py
│   │   ├── run_events.py                  # SSE endpoint
│   │   ├── patches.py
│   │   ├── executions.py
│   │   ├── approvals.py
│   │   ├── artifacts.py
│   │   ├── memories.py
│   │   ├── usage.py
│   │   ├── audit.py
│   │   └── health.py
│   ├── middleware/
│   │   ├── request_context.py
│   │   ├── auth.py
│   │   ├── csrf.py
│   │   └── rate_limit.py
│   ├── dependencies/
│   │   ├── permissions.py
│   │   ├── tenant.py
│   │   └── pagination.py
│   └── presenters/                        # safe response shaping
├── tests/
│   ├── unit/
│   ├── contract/
│   └── integration/
├── pyproject.toml
└── README.md
```

Routers call application services in shared Python packages. They do not import
SQLAlchemy models for queries or contain verification rules.

## 5. Worker application

```text
apps/workers/
├── repomind_workers/
│   ├── celery_app.py                      # queues, routes, serializers, retry defaults
│   ├── ingest_tasks.py
│   ├── index_tasks.py
│   ├── agent_tasks.py
│   ├── maintenance_tasks.py
│   ├── reconcile_tasks.py
│   └── signals.py                         # tracing and worker lifecycle hooks
├── tests/
├── pyproject.toml
└── README.md
```

Task modules parse IDs, lease the target row, call a package service and record
outcomes. They contain no retrieval, parsing, graph or policy logic.

## 6. Shared Python packages

```text
packages/python/
├── repomind_core/                         # settings, errors, logging, tracing, IDs, crypto, redaction, storage client, queue client
├── repomind_db/                           # engine, sessions, base models, RLS helpers, migrations
│   └── migrations/
├── repomind_identity/                     # organizations, users, sessions, roles, API keys, OIDC
├── repomind_projects/                     # projects, repositories, credentials, sync requests
├── repomind_ingest/                       # source validation, fetch hardening, inventory, scan, stage orchestration
├── repomind_codeintel/                    # language registry, Tree-sitter query packs, parsers, facts, resolvers, graph queries, chunkers
├── repomind_retrieval/                    # query planning, lexical/vector/symbol/graph search, fusion, rerank client, context packing
├── repomind_runs/                         # run state machine, leases, budgets, events, policy engine, reports
├── repomind_agents/                       # LangGraph graphs, nodes, roles, tool registry, output validators, prompt loader
├── repomind_sandbox/                      # runner client, test plans, patch validators, execution normalization, test comparison
├── repomind_memory/                       # memory validation, lifecycle, retrieval, usage links
├── repomind_ops/                          # usage, audit, retention, reconciliation, health registry
└── repomind_evals/                        # dataset loading, harness runners, grading, metric reports
```

Each package has the same internal shape where relevant:

```text
repomind_<module>/
├── __init__.py                            # public interface
├── models.py                              # tables owned by this module
├── schemas.py                             # domain and command schemas
├── service.py                             # application services and transactions
├── repositories.py                        # data access for owned tables
├── policies.py                            # pure rules, if any
└── tests/                                 # unit tests for this package
```

Dependency direction rules:

- `repomind_core` depends on no domain package.
- Domain packages may depend on `repomind_core` and `repomind_db`, and on public
  interfaces of other domain packages listed in [04](04-frontend-backend-architecture.md).
- `repomind_codeintel` does not import `repomind_agents` or retrieval.
- `repomind_agents` uses retrieval, sandbox, memory and run services through
  interfaces. It does not import web or API code.
- `repomind_sandbox` has no dependency on `repomind_agents` or memory.
- Import cycles fail lint checks.
- The sandbox runner service may reuse `repomind_core` pieces only if they do not
  pull in database or product settings. When in doubt, the runner keeps a small
  local copy of policy types and shares schemas by file, not package import.

Alembic migrations are centralized in `repomind_db/migrations` but table models
stay in their owning module. Migration files name the owning module in the
message and review checklist.

## 7. TypeScript packages

```text
packages/ts/
├── api-client/                            # generated from OpenAPI; thin fetch/SSE wrapper helpers
│   ├── src/
│   ├── package.json
│   └── tsconfig.json
└── ui/                                    # shared design primitives with no API or domain imports
    ├── src/
    ├── package.json
    └── tsconfig.json
```

Rules:

- `api-client` generated files are not edited by hand. Regeneration is a script
  and a CI check. Wrapper helpers for errors, pagination and SSE may live beside
  generated code in a clearly separated `src/helpers` folder.
- `ui` has no feature knowledge, API calls or organization state.
- The package manager and workspace tool are chosen in M0. They must be open
  source and lockfile-pinned.

## 8. Deployable services

```text
services/
├── model-gateway/
│   ├── repomind_gateway/
│   │   ├── main.py
│   │   ├── profiles.py                    # model profile loading and capability checks
│   │   ├── adapters/                      # OpenAI-compatible, vLLM, Ollama, embedding, rerank
│   │   ├── validation.py                  # schema validation and repair prompts
│   │   ├── routing.py                     # fallback, concurrency, circuit breakers
│   │   ├── usage.py
│   │   └── redaction.py
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
└── sandbox-runner/
    ├── repomind_runner/
    │   ├── main.py
    │   ├── api.py                         # internal mTLS endpoints
    │   ├── policy.py                      # independent spec validation and profile enforcement
    │   ├── materialize.py                 # safe fetch, hash checks, archive extraction, patch apply
    │   ├── docker_backend.py              # container create, watch, kill, cleanup
    │   ├── collectors.py                  # output caps, redaction, hashing, signed upload
    │   ├── adapters/                      # trusted pytest adapter and result parsers
    │   └── idempotency.py
    ├── tests/
    ├── Dockerfile
    └── pyproject.toml
```

The runner has its own policy file loader. It does not trust the worker's claim
that limits are valid; it re-validates against the policy bundle installed on
the runner host.

## 9. Configuration

```text
configs/
├── prompts/
│   ├── manifest.yaml                      # prompt bundle version and hashes
│   ├── triage/v1.md
│   ├── analyst/v1.md
│   ├── investigator/v1.md
│   ├── repair_planner/v1.md
│   ├── patch_author/v1.md
│   ├── test_author_repro/v1.md
│   ├── test_author_regression/v1.md
│   ├── verifier/v1.md
│   ├── critic/v1.md
│   └── reporter/v1.md
├── models/
│   ├── profiles.example.yaml              # local defaults and optional hosted example
│   └── prices.example.yaml                # empty by default; operators supply prices
├── policies/
│   ├── verification/verify-1.yaml         # verification criteria and outcome rules
│   ├── sandbox/default.yaml               # limits, profiles, network modes
│   ├── patch/default.yaml                 # size limits, protected paths
│   ├── budgets/default.yaml
│   └── retention/default.yaml
└── schemas/
    ├── agent_outputs/                     # JSON Schemas generated from or aligned with Pydantic models
    └── events/                            # event payload schemas
```

Rules:

- Prompt files have explicit versions and are loaded by manifest hash. Editing a
  prompt creates a new version. Old versions stay until no retained run needs
  them for display or audit.
- Policy files are reviewed like code. A policy change needs tests and a new
  version identifier.
- No real endpoint keys, tokens or customer data live in this folder.
- The sandbox policy bundle copied to runner hosts must match the version the
  control plane expects. Mismatch fails readiness.

## 10. Sandbox images

```text
sandbox-images/
├── shared/
│   ├── harness/                           # trusted adapters and result writers copied into images
│   └── redaction/                         # output redaction rules used by the adapter or runner
├── python-pytest/
│   ├── Dockerfile                         # pinned Python, Pytest, trusted adapter entry point
│   ├── versions/
│   │   └── 3.11/                          # version pins and lockfiles
│   └── tests/                             # image conformance fixtures
└── node-test/                             # future adapter, not v1
```

Images are built and signed in CI. Repository content is never an image build
context. Dependencies in images are pinned by hash and scanned.

## 11. Infrastructure

```text
infra/
├── compose/
│   ├── base.yaml
│   ├── dev.override.yaml
│   ├── team.override.yaml
│   ├── observability.override.yaml
│   └── runner.yaml
├── runner/
│   ├── install-rootless-docker.sh
│   ├── runner.service
│   ├── firewall-rules.md
│   └── runner-policy.yaml
├── kubernetes/
│   ├── base/                              # API, web, workers, gateway
│   ├── data/                              # optional PostgreSQL, Redis, object storage
│   ├── observability/
│   └── policies/                          # NetworkPolicies, Pod Security, quotas
├── observability/
│   ├── otel-collector/config.yaml         # allowlists, redaction, sampling, exporters
│   ├── prometheus/rules/                  # recording and alert rules
│   ├── grafana/dashboards/                # provisioned dashboards as JSON
│   ├── grafana/provisioning/
│   ├── loki/config.yaml
│   └── tempo/config.yaml
└── backup/
    ├── postgres/                          # pgBackRest or pg_dump jobs
    ├── object-store/                      # mirror and checksum jobs
    └── restore-check/                     # verification script design
```

The top-level `compose.yaml` and `compose.runner.yaml` include or reference these
files. Operator scripts that control Docker or host services are reviewed as
security-sensitive.

## 12. Tests, evaluation and scripts

```text
tests/
├── integration/
│   ├── conftest.py
│   ├── test_snapshots.py
│   ├── test_runs_and_leases.py
│   ├── test_events_sse.py
│   ├── test_sandbox_runner.py
│   └── ...
├── e2e/
├── security/
│   ├── test_sandbox_conformance.py
│   ├── test_network_isolation.py
│   ├── test_secret_canaries.py
│   ├── test_prompt_injection.py
│   ├── test_ssrf.py
│   └── test_tenant_isolation.py
├── performance/
├── resilience/
├── conftest.py
└── fixtures/
    ├── repos/                             # small synthetic Python, TS and JS repositories
    ├── malicious/                         # hostile fixture repositories
    └── model_responses/                   # fake gateway fixtures
evals/
├── datasets/
│   ├── manifest.yaml                      # dataset versions, licenses, hashes
│   ├── smoke/
│   ├── curated/
│   ├── adversarial/
│   └── retrieval/
├── harness/                               # evaluation runner, hidden-test runner, graders, metric reports
└── reports/                               # release reports with pinned versions; no customer data
scripts/
├── dev/                                   # local setup, fixture loading, OpenAPI client regeneration
├── ci/                                    # lint, test, image build and scan helpers
└── operator/                              # backup, restore verification, runner drain, retention trigger
```

Large repository checkouts and test archives are not stored in Git. Dataset
manifests name external archives by immutable hash and license. Hidden tests
for the private holdout live only in the restricted evaluation environment, not
in the public repository.

## 13. Ownership and change rules

| Path | Owner | Required review |
| --- | --- | --- |
| `apps/web` | Frontend | Frontend reviewer; accessibility check for core flow changes. |
| `apps/api`, shared domain packages | Backend | Backend reviewer; API contract check for route changes. |
| `repomind_agents`, `configs/prompts` | AI engineering | AI reviewer; evaluation smoke report for prompt, graph or model changes. |
| `repomind_retrieval`, `repomind_codeintel` | Search and code intelligence | Retrieval metrics on changed config or chunking. |
| `repomind_runs` policy engine | Backend plus QA | Policy tests and evaluation impact review. |
| `services/sandbox-runner`, `configs/policies/sandbox`, `sandbox-images` | Security plus platform | Security reviewer; adversarial suite run. |
| `services/model-gateway` | AI platform | AI and security review for egress or provider changes. |
| `infra`, `compose*.yaml` | Platform | Platform and security review. |
| `docs/repomind` | Architecture | Architecture review for decision changes. |

## 14. What must never be committed

- Real credentials, tokens, private keys, certificates, master keys or `.env`
  files with values.
- Customer repositories, snapshots, run logs, reports, prompts with user text,
  or evaluation data without a license and storage plan.
- Model weights. They are fetched or mounted from external storage by digest.
- Generated build output, coverage data, database dumps, local caches or large
  binary test fixtures unless explicitly approved.
- Signed URLs or presigned artifacts.

## 15. Acceptance checks for the structure

1. Each deployable app and service has its own build context and README.
2. Every domain package can be imported in a dependency test without cycles or
   forbidden imports.
3. The sandbox runner builds and tests without installing product database or
   agent packages.
4. The generated API client has a CI check that fails on manual edits or drift.
5. Policy and prompt files have version identifiers that appear in run records.
6. No secrets or dataset checkouts are tracked by Git, verified by secret scan
   and ignore rules.
7. Unit tests live with their packages, and cross-service tests live in the
   top-level `tests` tree. Running the documented commands executes both sets.
