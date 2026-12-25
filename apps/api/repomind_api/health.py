"""Liveness and readiness endpoints."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response, status

from repomind_core.health import HealthService, LivenessResponse, ReadinessResponse

router = APIRouter(tags=["health"])


def get_health_service(request: Request) -> HealthService:
    """Return the health service created by the application lifespan."""

    return cast(HealthService, request.app.state.health_service)


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


@router.get(
    "/health/live",
    response_model=LivenessResponse,
    summary="Liveness probe",
)
async def liveness(service: HealthServiceDep) -> LivenessResponse:
    """Report that the API process is alive without touching dependencies."""

    return service.liveness()


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "At least one backing dependency is unavailable.",
        }
    },
    summary="Readiness probe",
)
async def readiness(response: Response, service: HealthServiceDep) -> ReadinessResponse:
    """Report whether PostgreSQL and Redis are reachable."""

    result = await service.readiness()
    if result.status != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
