# RepoMind

**[🚀 Open RepoMind Live Demo](https://repomind-web-wp3a.onrender.com)**  
API: https://repomind-api-d4ao.onrender.com

RepoMind is a self-hosted autonomous software engineering platform. It ingests repositories, builds code intelligence, runs agents, repairs code, verifies changes, reviews security, and evaluates results.

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:3000. API docs at http://localhost:8000/api/v1/docs.

## Local checks without Docker

```bash
bash scripts/check.sh
```

## Stack

| Layer      | Tools                                                     |
| ---------- | --------------------------------------------------------- |
| Web        | Next.js 16, React 19, TypeScript, Tailwind CSS, shadcn/ui |
| API        | FastAPI, Pydantic settings, Uvicorn, SQLAlchemy async     |
| Data       | PostgreSQL 16 with pgvector, Alembic, Redis 7             |
| Workers    | Celery with Redis broker                                  |
| Python     | uv workspace, Ruff, mypy, pytest                          |
| JavaScript | npm workspaces, ESLint, Prettier, Vitest                  |

## Packages

- context-engine: context assembly.
- code-intelligence: symbols and dependencies.
- retrieval: hybrid retrieval.
- llm: provider gateway.
- orchestration: LangGraph engine.
- agents: planner and analyst.
- debugger: autonomous debugger.
- repair: patch engine.
- verification: test runner.
- review: reviewer and security analyst.
- memory: persistent memory.
- evaluation: benchmark platform.
- workflows: advanced engineering workflows.
- hardening: security and resilience.
- observability: tracing and metrics.

## Documentation

- Architecture: ARCHITECTURE.md
- Setup: docs/setup.md
- Deployment: docs/deployment.md
- API: docs/api.md
- Security: docs/security.md
- Known limitations: docs/known-limitations.md
- Demo: docs/demo.md
- Interview guide: docs/interview.md
- Release report: docs/release-report.md

## License

See LICENSE (if present).
PY
