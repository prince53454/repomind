"""Background job integration endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from repomind_api.auth import CurrentUser
from repomind_api.schemas import EnqueueJobRequest, EnqueueJobResponse
from repomind_core.config import Settings, get_settings
from repomind_workers.celery_app import celery_app

router = APIRouter(tags=["jobs"])

ALLOWED_JOBS = {"repomind.noop", "repomind.echo"}


@router.post(
    "/jobs",
    response_model=EnqueueJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enqueue a background job",
)
async def enqueue_job(
    payload: EnqueueJobRequest,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> EnqueueJobResponse:
    if payload.job_name not in ALLOWED_JOBS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown job")
    result = celery_app.send_task(payload.job_name, kwargs={"payload": payload.payload})
    return EnqueueJobResponse(job_id=str(result.id), status="queued")
