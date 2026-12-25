#!/usr/bin/env bash
# Install local dependencies and prepare Git hooks for RepoMind.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example."
fi

echo "Installing the Python workspace with uv..."
uv sync

echo "Installing JavaScript dependencies with npm..."
npm ci

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Installing pre-commit hooks..."
  uv run pre-commit install
else
  echo "No Git repository yet. After git init, run: uv run pre-commit install"
fi

echo "Setup complete. Next step: docker compose up --build"
