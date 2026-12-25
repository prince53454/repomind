"""Shared Pydantic schemas for the RepoMind API."""

from __future__ import annotations

import uuid
from typing import TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class PagedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadinessResponse(BaseModel):
    status: str
    database: str
    redis: str


class EnqueueJobRequest(BaseModel):
    job_name: str = Field(min_length=1, max_length=120)
    payload: dict[str, object] = Field(default_factory=dict)


class EnqueueJobResponse(BaseModel):
    job_id: str
    status: str


class LiveUpdateEvent(BaseModel):
    event: str
    data: dict[str, object]
    organization_id: uuid.UUID | None = None
