# API Documentation

Base URL: http://localhost:8000/api/v1

## Health

- GET /health/live
- GET /health/ready

## Auth

- POST /auth/register
- POST /auth/login
- POST /auth/refresh
- POST /auth/logout

## Repositories

- POST /repositories
- GET /repositories
- GET /repositories/{id}

## Ingestion

- POST /ingestion/jobs
- GET /ingestion/jobs/{id}

## Retrieval

- POST /retrieval/search

Interactive docs: /docs (Swagger) and /redoc.
PY
