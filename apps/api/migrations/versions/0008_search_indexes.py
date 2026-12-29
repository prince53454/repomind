"""Add a full-text index for SQL-backed hybrid search.

Revision ID: 0008_search_indexes
Revises: 0007_symbol_indexes
Create Date: 2026-12-25 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_search_indexes"
down_revision: str | None = "0007_symbol_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    vector_schema = bind.execute(sa.text("SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE e.extname = 'vector'")).scalar_one()
    quote = bind.dialect.identifier_preparer.quote
    qualified_chunks = f"{quote(vector_schema)}.code_chunks"
    inspector = sa.inspect(bind)
    chunk_indexes = {item["name"] for item in inspector.get_indexes("code_chunks", schema=vector_schema)}

    # Parallel index builds need a large /dev/shm in containers. Build in one
    # process so the migration also works with the default Docker shm size.
    op.execute("SET LOCAL max_parallel_maintenance_workers = 0")
    op.execute("SET LOCAL maintenance_work_mem = '128MB'")

    if "ix_code_chunks_content_fts" not in chunk_indexes:
        op.execute(
            f"CREATE INDEX ix_code_chunks_content_fts ON {qualified_chunks} "
            "USING gin (to_tsvector('simple', left(content, 20000)))"
        )


def downgrade() -> None:
    bind = op.get_bind()
    vector_schema = bind.execute(sa.text("SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE e.extname = 'vector'")).scalar_one()
    inspector = sa.inspect(bind)
    chunk_indexes = {item["name"] for item in inspector.get_indexes("code_chunks", schema=vector_schema)}
    if "ix_code_chunks_content_fts" in chunk_indexes:
        op.drop_index("ix_code_chunks_content_fts", table_name="code_chunks", schema=vector_schema)
