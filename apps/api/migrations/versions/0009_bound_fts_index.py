"""Bound the full-text index expression to avoid oversized tsvectors.

PostgreSQL rejects a tsvector larger than 1 MB, which happens for huge
generated chunks when the index indexes the whole content. The index and the
search query now both use left(content, 20000).

Revision ID: 0009_bound_fts_index
Revises: 0008_search_indexes
Create Date: 2026-12-25 22:15:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_bound_fts_index"
down_revision: str | None = "0008_search_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _vector_schema(bind: sa.Connection) -> str:
    return bind.execute(
        sa.text(
            "SELECT n.nspname FROM pg_extension e "
            "JOIN pg_namespace n ON n.oid = e.extnamespace "
            "WHERE e.extname = 'vector'"
        )
    ).scalar_one()


def _index_definition(bind: sa.Connection) -> str | None:
    return bind.execute(
        sa.text(
            "SELECT indexdef FROM pg_indexes "
            "WHERE schemaname = :schema AND tablename = 'code_chunks' "
            "AND indexname = 'ix_code_chunks_content_fts'"
        ),
        {"schema": _vector_schema(bind)},
    ).scalar()


def upgrade() -> None:
    bind = op.get_bind()
    definition = _index_definition(bind)
    if definition is not None and "left(content" in definition:
        return
    op.execute("SET LOCAL max_parallel_maintenance_workers = 0")
    op.execute("SET LOCAL maintenance_work_mem = '128MB'")
    schema = bind.dialect.identifier_preparer.quote(_vector_schema(bind))
    op.execute(f"DROP INDEX IF EXISTS {schema}.ix_code_chunks_content_fts")
    op.execute(
        f"CREATE INDEX ix_code_chunks_content_fts ON {schema}.code_chunks "
        "USING gin (to_tsvector('simple', left(content, 20000)))"
    )


def downgrade() -> None:
    bind = op.get_bind()
    definition = _index_definition(bind)
    if definition is None:
        return
    schema = bind.dialect.identifier_preparer.quote(_vector_schema(bind))
    op.execute(f"DROP INDEX IF EXISTS {schema}.ix_code_chunks_content_fts")
    op.execute(
        f"CREATE INDEX ix_code_chunks_content_fts ON {schema}.code_chunks "
        "USING gin (to_tsvector('simple', content))"
    )
