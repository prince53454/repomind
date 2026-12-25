"""Add ingestion job tracking table.

Revision ID: 0004_ingestion_jobs
Revises: 0003_repos_domain
Create Date: 2026-12-24 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from sqlalchemy.engine import Connection

from repomind_api import models as _models  # noqa: F401
from repomind_core.db import Base

revision: str = "0004_ingestion_jobs"
down_revision: str | None = "0003_repos_domain"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EXISTING_TABLES = {"ingestion_jobs"}


def upgrade() -> None:
    bind: Connection = op.get_bind()
    for table in Base.metadata.sorted_tables:
        if table.name != "ingestion_jobs":
            continue
        table.create(bind, checkfirst=True)


def downgrade() -> None:
    bind: Connection = op.get_bind()
    for table in reversed(Base.metadata.sorted_tables):
        if table.name != "ingestion_jobs":
            continue
        table.drop(bind, checkfirst=True)
