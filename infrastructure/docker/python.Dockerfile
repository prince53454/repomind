# syntax=docker/dockerfile:1.7
# Shared image for the API, migration job and Celery worker.
FROM python:3.13-slim AS builder
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv
RUN pip install --no-cache-dir "uv==0.13.15"
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY apps/api ./apps/api
COPY workers ./workers
COPY packages ./packages
RUN uv sync --frozen --no-dev

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --system --gid 10001 repomind \
    && useradd --system --uid 10001 --gid repomind --create-home repomind \
    && mkdir -p /var/lib/repomind/repos \
    && chown -R repomind:repomind /var/lib/repomind
WORKDIR /app
COPY --from=builder --chown=repomind:repomind /app /app
USER repomind
EXPOSE 8000
CMD ["uvicorn", "repomind_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
