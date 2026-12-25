# Setup Guide

## Prerequisites

- Python 3.12+
- Node.js 20+
- uv
- Docker and Docker Compose (optional)

## Local setup

```bash
cp .env.example .env
uv sync
cd apps/web && npm install
```

## Run API

```bash
uvicorn repomind_api.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

## Run web

```bash
cd apps/web && npm run dev
```

## Run workers

```bash
celery -A repomind_workers.celery_app:celery_app worker --loglevel=INFO
```

## Run checks

```bash
bash scripts/check.sh
```
PY
