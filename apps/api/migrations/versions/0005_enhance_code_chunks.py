"""Enhance code chunks with retrieval metadata.

Revision ID: 0005_code_chunks
Revises: 0004_ingestion_jobs
Create Date: 2026-12-24 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.types import TypeEngine

revision: str = "0005_code_chunks"
down_revision: str | None = "0004_ingestion_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    vector_schema = bind.execute(sa.text("SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE e.extname = 'vector'")).scalar_one()
    inspector = sa.inspect(bind)
    existing = {column["name"] for column in inspector.get_columns("code_chunks", schema=vector_schema)}
    columns: list[tuple[str, TypeEngine[Any]]] = [
        ("commit_sha", sa.String(64)),
        ("symbol_name", sa.String(300)),
        ("symbol_kind", sa.String(64)),
        ("language", sa.String(64)),
        ("chunk_type", sa.String(64)),
        ("parent_symbol_id", sa.Uuid()),
    ]
    for name, column_type in columns:
        if name not in existing:
            op.add_column("code_chunks", sa.Column(name, column_type, nullable=True), schema=vector_schema)
    fks = {fk["name"] for fk in inspector.get_foreign_keys("code_chunks", schema=vector_schema)}
    if "fk_code_chunks_parent_symbol" not in fks:
        op.create_foreign_key(
            "fk_code_chunks_parent_symbol",
            "code_chunks",
            "code_symbols",
            ["parent_symbol_id"],
            ["id"],
            ondelete="SET NULL",
            source_schema=vector_schema,
            referent_schema=vector_schema,
        )


def downgrade() -> None:
    op.drop_constraint("fk_code_chunks_parent_symbol", "code_chunks", type_="foreignkey")
    op.drop_column("code_chunks", "parent_symbol_id")
    op.drop_column("code_chunks", "chunk_type")
    op.drop_column("code_chunks", "language")
    op.drop_column("code_chunks", "symbol_kind")
    op.drop_column("code_chunks", "symbol_name")
    op.drop_column("code_chunks", "commit_sha")
