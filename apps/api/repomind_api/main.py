"""FastAPI application factory for the RepoMind control plane."""

from __future__ import annotations

import asyncio
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from repomind_api import __version__
from repomind_api.auth import router as auth_router
from repomind_api.event_routes import router as event_router
from repomind_api.exceptions import register_exception_handlers
from repomind_api.graph_routes import router as graph_router
from repomind_api.health import router as health_router
from repomind_api.ingestion_routes import router as ingestion_router
from repomind_api.insight_routes import router as insight_router
from repomind_api.job_runner import start_ingestion_worker, stop_ingestion_worker
from repomind_api.jobs import router as jobs_router
from repomind_api.live import router as live_router
from repomind_api.middleware import RequestContextMiddleware
from repomind_api.mission_routes import router as mission_router
from repomind_api.notification_routes import router as notification_router
from repomind_api.organizations import router as organizations_router
from repomind_api.repo_export_routes import router as repo_export_router
from repomind_api.repo_routes import router as repo_router
from repomind_api.repository_import_routes import router as repository_import_router
from repomind_api.retrieval_routes import router as retrieval_router
from repomind_api.security_routes import router as security_router
from repomind_api.test_lab_routes import router as test_lab_router
from repomind_core.config import Settings, get_settings
from repomind_core.db import create_db_engine, create_session_factory
from repomind_core.health import HealthService, make_database_check, make_redis_check
from repomind_core.logging import configure_logging

SERVICE_NAME = "api"


def _run_database_migrations() -> None:
    """Apply Alembic migrations before starting background workers."""
    repository_root = Path(__file__).resolve().parents[3]
    result = subprocess.run(
        ["alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
        cwd=repository_root,
        capture_output=True,
        check=False,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Database migration failed: "
            f"stdout={result.stdout[-4000:]} stderr={result.stderr[-4000:]}"
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API app with settings-driven logging, CORS and health checks."""

    resolved = settings or get_settings()
    configure_logging(
        level=resolved.log_level,
        json_logs=resolved.log_json,
        service=SERVICE_NAME,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Render supplies RENDER_SERVICE_ID for deployed services. Always run
        # migrations there, even if REPOMIND_ENVIRONMENT was accidentally set
        # to "test"; local test apps still skip migrations as before.
        import os

        is_render_service = bool(os.getenv("RENDER_SERVICE_ID"))
        if resolved.environment != "test" or is_render_service:
            await asyncio.to_thread(_run_database_migrations)
        engine = create_db_engine(
            resolved.database_url,
            pool_size=resolved.db_pool_size,
            max_overflow=resolved.db_max_overflow,
        )
        redis_client = Redis.from_url(
            resolved.redis_url,
            decode_responses=True,
            socket_connect_timeout=resolved.health_check_timeout_seconds,
            socket_timeout=resolved.health_check_timeout_seconds,
        )
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.redis = redis_client
        app.state.health_service = HealthService(
            service=SERVICE_NAME,
            version=__version__,
            timeout_seconds=resolved.health_check_timeout_seconds,
            checks={
                "database": make_database_check(engine),
                "redis": make_redis_check(redis_client),
            },
        )
        worker_task = start_ingestion_worker(app.state.session_factory, resolved)
        app.state.ingestion_worker = worker_task
        try:
            yield
        finally:
            await stop_ingestion_worker(worker_task)
            await redis_client.aclose()
            await engine.dispose()

    docs_enabled = resolved.environment != "production"
    app = FastAPI(
        title="RepoMind API",
        description=(
            "HTTP control plane for RepoMind: authentication, organizations, "
            "repository ingestion and retrieval, debugging, repairs, agents, "
            "security scanning, test lab and analytics."
        ),
        version=__version__,
        docs_url="/api/v1/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/v1/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(event_router, prefix="/api/v1")
    app.include_router(organizations_router, prefix="/api/v1")
    app.include_router(repo_router, prefix="/api/v1")
    app.include_router(graph_router, prefix="/api/v1")
    app.include_router(ingestion_router, prefix="/api/v1")
    app.include_router(retrieval_router, prefix="/api/v1")
    app.include_router(security_router, prefix="/api/v1")
    app.include_router(test_lab_router, prefix="/api/v1")
    app.include_router(insight_router, prefix="/api/v1")
    app.include_router(jobs_router, prefix="/api/v1")
    app.include_router(live_router, prefix="/api/v1")
    app.include_router(mission_router, prefix="/api/v1")
    app.include_router(notification_router, prefix="/api/v1")
    app.include_router(repo_export_router, prefix="/api/v1")
    app.include_router(repository_import_router, prefix="/api/v1")

    return app


app = create_app()
