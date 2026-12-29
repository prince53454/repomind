"""Store the clone URL on ingestion jobs for background processing.

Revision ID: 0006_job_clone_url
Revises: 0005_code_chunks
Create Date: 2026-12-25 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_job_clone_url"
down_revision: str | None = "0005_code_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    schema = bind.execute(sa.text("SELECT current_schema()")).scalar_one()
    inspector = sa.inspect(bind)
    existing = {column["name"] for column in inspector.get_columns("ingestion_jobs", schema=schema)}
    if "clone_url" not in existing:
        op.add_column(
            "ingestion_jobs",
            sa.Column("clone_url", sa.String(length=1000), nullable=True),
            schema=schema,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {column["name"] for column in inspector.get_columns("ingestion_jobs", schema=schema)}
    if "clone_url" in existing:
        op.drop_column("ingestion_jobs", "clone_url")
