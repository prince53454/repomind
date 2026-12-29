"""Repair the ingestion job table if an earlier migration was stamped.

Revision ID: 0010_repair_ingestion_jobs
Revises: 0009_bound_fts_index
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from repomind_api import models as _models  # noqa: F401
from repomind_core.db import Base

revision: str = "0010_repair_ingestion_jobs"
down_revision: str | None = "0009_bound_fts_index"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    table = Base.metadata.tables["ingestion_jobs"]
    # Resolve through PostgreSQL's active search_path, not SQLAlchemy's cached
    # default schema: RepoMind stores domain tables alongside pgvector.
    exists = bind.execute(
        sa.text("SELECT to_regclass('ingestion_jobs')")
    ).scalar()
    if exists is None:
        table.create(bind, checkfirst=False)


def downgrade() -> None:
    bind = op.get_bind()
    table = Base.metadata.tables["ingestion_jobs"]
    table.drop(bind, checkfirst=True)
