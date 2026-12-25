# Infrastructure

This folder contains the container recipes for local development and the
foundation deployment.

## Images

| File                       | Purpose                                                                                                                                                               |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `docker/python.Dockerfile` | Shared Python image for the API, Alembic migration job and Celery worker. Installs the locked `uv` workspace with production dependencies only and runs as UID 10001. |
| `docker/web.Dockerfile`    | Multi-stage Next.js image. Builds the web app with `NEXT_PUBLIC_API_BASE_URL` and serves it with `next start` on port 3000 as the `node` user.                        |

The Python image installs `uv==0.13.15` from PyPI in the builder stage to match `uv.lock`.
`NEXT_PUBLIC_API_BASE_URL` is a browser-visible value. It is read at build time,
so rebuild the web image when the API origin changes.

## Compose stack

`docker-compose.yml` at the repository root defines these services:

| Service   | Image / build            | Port                     | Notes                                                                               |
| --------- | ------------------------ | ------------------------ | ----------------------------------------------------------------------------------- |
| `db`      | `pgvector/pgvector:pg16` | `${POSTGRES_PORT:-5432}` | Data is kept in the `postgres_data` volume.                                         |
| `redis`   | `redis:7-alpine`         | `${REDIS_PORT:-6379}`    | Broker only. Persistence is disabled.                                               |
| `migrate` | Python image             | none                     | Runs `alembic upgrade head` once and exits. Blocks API and worker start on success. |
| `api`     | Python image             | `${API_PORT:-8000}`      | Runs Uvicorn. Health: `/api/v1/health/live` and `/api/v1/health/ready`.             |
| `worker`  | Python image             | none                     | Runs the Celery worker with concurrency 1. Health uses `celery inspect ping`.       |
| `web`     | Web image                | `${WEB_PORT:-3000}`      | Serves the Next.js app. Starts after the API is healthy.                            |

Compose reads values from the root `.env` when it exists. Every variable has a
safe local default, so the stack also starts without a `.env` file.

## Commands

```bash
cp .env.example .env
docker compose up --build
docker compose ps
docker compose logs -f api worker
docker compose down
docker compose down --volumes
```

`docker compose down --volumes` deletes the local PostgreSQL data.

## Local checks without Docker

```bash
bash scripts/check.sh
```

This runs Ruff, mypy, pytest, ESLint, Prettier, TypeScript, Vitest and the
Next.js production build. It does not start containers or connect to
PostgreSQL or Redis.
