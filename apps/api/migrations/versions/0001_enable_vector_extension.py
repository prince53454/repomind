"""Enable the pgvector extension.

Revision ID: 0001_enable_vector_extension
Revises:
Create Date: 2026-12-24 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_enable_vector_extension"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Install pgvector in the current database."""

    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    """Remove pgvector when no indexed schema objects depend on it."""

    op.execute("DROP EXTENSION IF EXISTS vector")
