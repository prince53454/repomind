"""Index symbol reference columns used by cascade actions.

Revision ID: 0007_symbol_indexes
Revises: 0006_job_clone_url
Create Date: 2026-12-25 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_symbol_indexes"
down_revision: str | None = "0006_job_clone_url"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create_index_if_missing(table: str, index: str, column: str) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {item["name"] for item in inspector.get_indexes(table)}
    if index not in existing:
        op.create_index(index, table, [column], unique=False)


def upgrade() -> None:
    _create_index_if_missing(
        "code_dependencies", "ix_code_dependencies_target_symbol_id", "target_symbol_id"
    )
    _create_index_if_missing("code_chunks", "ix_code_chunks_parent_symbol_id", "parent_symbol_id")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    deps = {item["name"] for item in inspector.get_indexes("code_dependencies")}
    if "ix_code_dependencies_target_symbol_id" in deps:
        op.drop_index("ix_code_dependencies_target_symbol_id", table_name="code_dependencies")
    chunks = {item["name"] for item in inspector.get_indexes("code_chunks")}
    if "ix_code_chunks_parent_symbol_id" in chunks:
        op.drop_index("ix_code_chunks_parent_symbol_id", table_name="code_chunks")
