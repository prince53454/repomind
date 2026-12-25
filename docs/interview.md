# Technical Interview Guide

## Architecture

- Monorepo with uv and npm workspaces.
- FastAPI async API with SQLAlchemy.
- Celery workers with Redis.
- Next.js frontend.

## Key design decisions

- LangGraph for orchestration with checkpointing.
- In-memory fallbacks for local tests.
- Pydantic settings with validation.

## Security

- Argon2 passwords, JWT, CSRF, rate limiting.
- Multi-tenant scoping.

## Testing

- pytest with fakes; vitest for web.
- Ruff and mypy in CI.
PY
