# Contributing to RepoMind

## Scope

This repository is the RepoMind foundation. Do not add placeholder or fake product features. New product behavior must follow the [engineering specification](docs/repomind/README.md) and must be real, tested and documented.

Keep changes small and focused. Do not change files in `docs/repomind/` unless the change is a deliberate specification update.

## Prerequisites

- Python 3.13 through uv. The workspace supports Python 3.12 and newer.
- Node.js 24 or newer and npm 11 or newer.
- Docker Engine or Docker Desktop with Compose v2 for the full local stack.
- Git.

## Setup

```bash
bash scripts/setup.sh
git init -b main
uv run pre-commit install
```

The setup script copies `.env.example` to `.env`, runs `uv sync`, runs `npm ci`, and installs the pre-commit hook if the folder is already a Git repository.

Run `git init -b main` before `pre-commit install` if the repository is new. The pre-commit hook runs when the repository exists.

## Local stack

```bash
docker compose up --build
```

The migration service runs before the API and worker. Readiness must return HTTP 200 before the stack is healthy:

```bash
curl http://localhost:8000/api/v1/health/ready
```

Reset local data with `docker compose down --volumes`.

## Checks before a commit

Run the full check set:

```bash
bash scripts/check.sh
```

Or run individual checks:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy apps workers packages tests
uv run pytest
npm run lint:js
npm run format:check:js
npm run typecheck:js
npm run test:js
npm run build:web
```

Format code with:

```bash
npm run format
```

This runs Prettier on JavaScript, TypeScript, JSON, CSS, Markdown and YAML files, and Ruff format on Python files. `docs/` is excluded from Prettier so the specification keeps its hand-written layout.

## Pull requests and CI

CI runs three jobs on every push to `main` and on every pull request:

1. **Python:** install with `uv sync --frozen`, then Ruff lint, Ruff format check, mypy and pytest.
2. **Web:** `npm ci`, then ESLint, Prettier check, TypeScript, Vitest and the Next.js production build.
3. **Compose smoke:** build and start the full Compose stack, wait for API readiness, check the web page, then stop the stack.

A pull request should pass all three jobs. Report checks that you could not run locally.

## Code rules

- Python code must pass Ruff and strict mypy. Tests live under `tests/`.
- TypeScript code must pass strict TypeScript checks and ESLint. Use `import type` for type-only imports.
- Web UI primitives live in `apps/web/src/components/ui/` and follow the shadcn/ui pattern. Shared API shapes live in `packages/shared-types`.
- Keep settings in `repomind_core.config.Settings`. Use the `REPOMIND_` prefix. Add new variables to `.env.example`.
- Use `repomind_core.logging.get_logger` for Python logs. Do not log secrets. Sensitive keys are redacted centrally.
- Never commit `.env`, credentials, tokens or local data. Use `.env.example` for defaults.
- Add a migration for every schema change. Do not edit applied migrations.
- Keep health endpoints cheap. Liveness must not touch dependencies.
- Do not commit generated build output such as `.next/`, `.venv/`, `node_modules/`, coverage or cache folders.

## Adding a dependency

- Python: add it to the member `pyproject.toml` under `apps/` or `packages/`, then run `uv lock` and `uv sync`.
- JavaScript: add it to the workspace package with `npm install <package> --workspace <name>`, then commit the updated `package-lock.json`.

Keep versions pinned for JavaScript tooling. Keep the lock file in sync with the manifest.

## Reporting a problem

Include the command you ran, the exact error, your operating system, and whether you used Docker Compose or a direct local setup. Remove secrets and private repository data from logs and screenshots.
