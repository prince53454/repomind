# RepoMind Foundation Architecture

This document describes the code in this repository. The target product architecture is defined in the [engineering specification](docs/repomind/03-system-architecture.md). This build provides only the infrastructure foundation.

## Goals of this build

- One local command starts the web app, API, database migration, worker, PostgreSQL and Redis.
- Settings, logging, health checks and database access are shared Python code.
- The web app reads a real health endpoint. It does not show invented data.
- No product workflows, agents, parsing, retrieval or evaluation logic exist yet.

## System view

```text
Browser
  |
  | HTTP :3000
  v
apps/web (Next.js)
  |
  | GET /api/v1/health/ready  (browser-visible API origin)
  v
apps/api (FastAPI)  ---- Redis (readiness ping, CORS, request logs)
  |
  | SQLAlchemy async
  v
PostgreSQL 16 + pgvector

workers (Celery) ---- Redis (broker)
  |
  | no product tasks yet
  v
(ready for future jobs)
```

In Docker Compose, a one-shot `migrate` service applies Alembic migrations before the API and worker start.

## Components

### Web app: `apps/web`

- Next.js App Router with React and TypeScript.
- Tailwind CSS 4 with CSS variables and shadcn/ui-style primitives in `src/components/ui/`.
- `src/lib/api.ts` calls the readiness endpoint. It validates the JSON with runtime guards from `@repomind/shared-types`.
- `src/components/health-status.tsx` shows loading, ready, not-ready and API-unreachable states. It shows component status and latency from the API response only.
- `src/app/page.tsx` explains that this is a foundation build and lists the configured components and the missing product features.
- The browser calls the API at `NEXT_PUBLIC_API_BASE_URL`. The API allows CORS from the local web origins in development. In a production deployment, serve both behind one origin and leave the URL empty.

### Shared TypeScript types: `packages/shared-types`

This package exports the health response types, runtime guards and the `API_ROUTES` constants. The web app and future clients use it. It has no runtime dependencies and is built with Vitest tests.

### API: `apps/api`

- `repomind_api.main.create_app` builds the FastAPI app from typed settings.
- The lifespan opens a SQLAlchemy async engine and a Redis async client, then closes both on shutdown.
- Readiness checks run concurrently with a timeout from settings. A failed check returns status `down` with a short error type, not the raw exception text.
- `RequestContextMiddleware` accepts a safe `X-Request-ID` or generates one, returns it in the response, logs one completion line and clears the log context.
- CORS uses the configured origin list.
- API docs are enabled outside the `production` environment at `/api/v1/docs`.
- Only health endpoints exist. There are no business routes.

### Workers: `workers`

`repomind_workers.celery_app` defines a Celery app named `repomind` with Redis as the broker. It uses JSON serialization, UTC, late acknowledgements, rejection on worker loss, prefetch 1 and a `default` queue. Results are ignored, and PostgreSQL is expected to own durable state. The worker configures centralized logging on the Celery `setup_logging` signal. There are no product tasks.

### Core package: `packages/core`

Shared Python code used by the API, workers and Alembic:

- `config.py`: Pydantic settings from `REPOMIND_*` variables and an optional `.env` file. URLs, pool sizes and timeouts are validated.
- `logging.py`: structlog plus the standard logging module share one formatter. Output is JSON or readable console text. Every line carries a service name, and sensitive keys are redacted.
- `db.py`: declarative base, async engine and session factory, plus a database ping.
- `health.py`: health response models, database and Redis checks, and a `HealthService` that aggregates checks.

### Scaffold packages

`packages/agent-core`, `packages/code-intelligence`, `packages/retrieval` and `packages/evaluation` are installable typed packages with only a namespace module. They are workspace members, so later work can add real modules without changing the workspace layout.

### Database migrations

Alembic configuration is in `apps/api/alembic.ini` and `apps/api/migrations/`. The migration environment reads `REPOMIND_DATABASE_URL`, uses SQLAlchemy's async engine and runs migrations through `connection.run_sync`.

The single revision, `0001_enable_vector_extension`, runs `CREATE EXTENSION IF NOT EXISTS vector`. Its downgrade drops the extension. No product tables exist yet.

### Infrastructure

- `infrastructure/docker/python.Dockerfile` builds one locked image for the API, migration job and worker. It uses `uv sync --frozen --no-dev` and runs as a non-root user.
- `infrastructure/docker/web.Dockerfile` builds the Next.js app in a builder stage and serves it with `next start` as the `node` user.
- `docker-compose.yml` defines `db`, `redis`, `migrate`, `api`, `worker` and `web`, with health checks and startup dependencies.
- `.github/workflows/ci.yml` runs the Python checks, the web checks and a Compose smoke test.

## Health contract

`GET /api/v1/health/live` returns HTTP 200 and does not touch PostgreSQL or Redis:

```json
{
  "status": "ok",
  "service": "api",
  "version": "0.1.0"
}
```

`GET /api/v1/health/ready` returns HTTP 200 when all checks pass and HTTP 503 when any check fails:

```json
{
  "status": "ready",
  "service": "api",
  "version": "0.1.0",
  "checks": {
    "database": { "status": "up", "latency_ms": 1.2, "detail": null },
    "redis": { "status": "up", "latency_ms": 0.4, "detail": null }
  }
}
```

A failed check has `status: "down"` and a short `detail` such as `timed out` or `check failed: OSError`. Response shape changes must update `packages/shared-types` and its tests.

## Data flow for startup

1. `db` and `redis` become healthy.
2. `migrate` applies migrations and exits with code 0.
3. `api` and `worker` start.
4. `api` passes its liveness health check.
5. `web` starts and serves the page.
6. The browser loads the page and requests readiness from the API.

If PostgreSQL or Redis is down, `api` stays up: liveness still returns 200 and readiness returns 503. This lets operators separate process failures from dependency failures.

## Security notes

- The API exposes no repository data and has no authentication yet because it has no protected resources.
- Containers for the web and Python services run as non-root users.
- Redis persistence is disabled in Compose because Redis is only a broker and cache.
- Logs redact sensitive keys such as `authorization`, `password`, `token`, `secret`, `cookie`, `database_url` and `redis_url`.
- API docs are disabled when `REPOMIND_ENVIRONMENT=production`.
- This build does not run untrusted repository code. Sandbox execution is a later milestone and must follow [execution security](docs/repomind/13-execution-security.md).
