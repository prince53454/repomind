#!/usr/bin/env bash
# Run all lint, format, type, test and build checks used by CI.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "Running Ruff lint and format check..."
uv run ruff check .
uv run ruff format --check .

echo "Running mypy..."
uv run mypy apps workers packages tests

echo "Running pytest..."
uv run pytest

echo "Running ESLint and Prettier check..."
npm run lint:js
npm run format:check:js

echo "Running TypeScript checks and Vitest..."
npm run typecheck:js
npm run test:js

echo "Building the Next.js app..."
npm run build:web

echo "All checks passed."
