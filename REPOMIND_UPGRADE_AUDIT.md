# RepoMind Upgrade Audit

Date: December 25, 2026

## 1. Scope and Method

This audit covers the existing repository at `C:\Users\jaisw\OneDrive\Desktop\Repo mind`.
I inspected the file tree, backend modules, frontend pages, tests, migrations, and configuration.
I ran the existing checks: backend pytest (174 passed, 1 skipped), web typecheck, lint, tests (11 passed), and build.

## 2. Existing Frontend Architecture

- Framework: Next.js (App Router) in `apps/web`.
- UI: React client components, Tailwind CSS, shadcn-style UI primitives in `src/components/ui`.
- Design system: CSS variables in `src/app/globals.css`, dark/light themes, Geist fonts.
- Layout: `AppShell` with sidebar, topbar, breadcrumbs, mobile sheet.
- Auth: `AuthProvider` (real JWT/cookie) plus a separate `PreviewSessionProvider` mock layer.
- Route guard: `RouteGuard` uses the preview session, not real auth.
- Data fetching: `useAsync` hook + `api-client.ts` (fetch with Bearer token + refresh).
- Pages: dashboard, repositories, workspace, debugging, repairs, test-lab, agents, knowledge, analytics, security, settings (models, integrations), admin, auth flows.

## 3. Existing Backend Architecture

- Framework: FastAPI in `apps/api/repomind_api`.
- ORM: SQLAlchemy async + Alembic migrations.
- Database: PostgreSQL with pgvector (Docker, port 5433).
- Cache/queue: Redis (Docker, port 6379).
- Background work: DB-backed ingestion worker in the API process (`job_runner.py`).
- Modules: auth, organizations, repo_routes, graph_routes, ingestion_routes, retrieval_routes, security_routes, test_lab_routes, insight_routes, jobs, live, health.

## 4. Current Routes and Components (Frontend)

- `/dashboard`: health + org count (real API).
- `/repositories`: add repo + ingest form; list with Workspace/Details links.
- `/repositories/[id]`: overview, files, jobs tabs; Re-index button; quick action links; Run full analysis.
- `/workspace`: symbol browser (paged, filterable).
- `/debugging`: create investigation, analyze evidence.
- `/repairs`: bug reports, patches approve/reject.
- `/test-lab`: static Python syntax verification.
- `/agents`: run retrieval analyst agent.
- `/knowledge`: (exists, not deeply inspected).
- `/analytics`: org aggregates.
- `/security`: findings, scan.
- `/settings/models`, `/settings/integrations`: now read-only env status.
- `/admin`: org list (thin).

## 5. Current Design System

- Tailwind CSS v4 with custom theme tokens.
- shadcn-style components: Button, Card, Badge, Input, Select, Table, Tabs, EmptyState, etc.
- Dark mode default. Animations: fade/scale/slide/toast/shimmer.
- ActivityFeed component added for live step narration.

## 6. Existing Authentication

- Backend: JWT access token in memory + rotated HttpOnly refresh cookie; CSRF cookie.
- Frontend: `AuthProvider` with login/register/verify/reset; `api-client` uses Bearer + refresh.
- Preview session: separate mock layer defaulting to admin; route guard uses it.
- Gap: route guard does not enforce real auth; pages render even when not logged in, then API calls fail.

## 7. Database Models and Migrations

- Models: Organization, Workspace, Repository, IngestionJob, RepositoryFile, CodeSymbol, CodeDependency, CodeChunk, RepositoryCommit, etc.
- Migrations through `0006_ingestion_job_clone_url`.
- Vector extension enabled. pgvector available.

## 8. Agent Orchestration and LangGraph

- Backend has `insight_routes.py` with investigations, bug reports, patches, agent runs.
- Agent run: deterministic retrieval analyst (no real LLM loop in verified runs).
- LLM gateway supports OpenAI/Anthropic/Gemini/Ollama per config, but not verified with real keys in this environment.
- No LangGraph usage found in inspected code.

## 9. Repository Ingestion

- Clone/fetch via git; file listing; symlink removal; 2 MiB text cap; skip lock/minified.
- Graph build optimized with indexes.
- Chunking + embedding (hash embeddings) batched.
- Background worker DB-backed with SKIP LOCKED, stale recovery, cancel requeue.
- Heavy repos: Django 250.8s, SymPy 358.4s observed.

## 10. AST Parsing and Dependency Analysis

- Python AST parsing in test lab (static syntax only).
- Code intelligence graph builder extracts symbols/deps.
- Other languages: file tracking; deep parsing varies.

## 11. Retrieval and Vector Search

- Hybrid search: BM25 + dense (hash embeddings) + sparse.
- Long-query rare-term handling improved.
- Cached per-repo index in API memory; first search 15-22s on large repos, cached ~0.5s.
- Benchmarks: SWE-bench Verified django Recall@10 0.65; sympy 0.867; CodeSearchNet sample Recall@10 0.967.

## 12. Code Investigation and Patch Generation

- Investigations collect evidence with citations.
- Bug reports and patches with approve/reject workflow.
- Patches are stored diffs; no automatic application to repo.
- No sandboxed verification of patches.

## 13. Test Execution and Sandboxing

- Test lab runs static Python syntax parsing only (`ast.parse`).
- Discovered test files marked `not_executed`.
- No sandboxed test runner exists.

## 14. Existing API Contracts

- REST under `/api/v1`.
- Auth, orgs, workspaces, repos, graph, ingestion, retrieval, security, test-lab, insights, jobs, live, health.
- OpenAPI disabled in production.

## 15. Deployment Configuration

- Docker compose: Postgres + Redis.
- API run via uvicorn; web via Next.js.
- `.env` holds secrets (Anthropic key needs rotation).
- CI workflow present in `.github/workflows/ci.yml`.

## 16. What Already Works

- Auth backend (login/register/refresh).
- Org/workspace/repo CRUD.
- Ingestion (sync and background worker).
- Hybrid search and retrieval.
- Graph and symbols (paged).
- Security scan (regex, deterministic).
- Test lab (static).
- Investigations, bug reports, patches.
- Agent runs (retrieval analyst).
- Analytics aggregates.
- Frontend pages wired to real API for core flows.

## 17. What Is Partially Implemented

- Real LLM provider integration (gateway exists, not verified with live keys).
- Frontend auth gating (preview session instead of real auth).
- Admin page (org list only).
- Settings models/integrations (now read-only status).
- Large-repo search latency (first build 15-22s).
- Memory usage (~750MB-1.1GB with cached indexes).

## 18. What Is Mocked

- Preview session (admin/member/signed-out toggle).
- User menu preview access radio group.
- Route guard uses preview session.
- Earlier preview data files (still present but settings pages no longer use them).

## 19. What Is Broken

- Nothing build-breaking observed. All checks pass.
- Frontend features fail silently when not authenticated (no redirect to login).
- Admin route guard uses mock session.

## 20. What Is Missing

- Sandboxed test execution.
- Real-time streaming updates (WebSocket/SSE).
- Voice interaction.
- JARVIS-style conversational command centre UI.
- Real auth enforcement in frontend.
- GitLab/Slack/artifact storage backends.
- Email delivery.
- Celery worker (only noop/echo; ingestion uses DB worker).
- DB-side pgvector search for scale.
- Patch application/verification automation.

## 21. What Should Be Reused

- Backend API contracts and DB models.
- Ingestion worker and graph builder.
- Hybrid retrieval and benchmarks.
- Frontend component library and design tokens.
- ActivityFeed for live narration.

## 22. What Must Be Refactored

- Frontend auth: replace preview session with real auth gating.
- Route guard: use real auth.
- Large-repo search: move index to DB-side pgvector.
- Agent layer: add real LLM loop with citations and tool use.
- Test lab: add sandboxed runner.
- UI: add real-time activity stream and conversational panel.

## 23. Non-Destructive Upgrade Principle

All upgrades must preserve working features. No mock data should replace real functionality. Every new capability must be additive and behind feature flags where possible.
