"""Add RepoMind data-layer tables, indexes and repository soft-delete columns.

Revision ID: 0003_repos_domain
Revises: 0002_auth_workspace
Create Date: 2026-12-24 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.engine import Connection

from repomind_api import models as _models  # noqa: F401
from repomind_core.db import Base

revision: str = "0003_repos_domain"
down_revision: str | None = "0002_auth_workspace"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EXISTING_TABLES = {
    "users",
    "organizations",
    "organization_memberships",
    "workspaces",
    "repositories",
    "repository_permissions",
    "user_sessions",
    "email_verification_tokens",
    "password_reset_tokens",
    "audit_logs",
}


def upgrade() -> None:
    bind: Connection = op.get_bind()
    vector_schema = bind.execute(
        sa.text(
            "SELECT n.nspname FROM pg_extension e "
            "JOIN pg_namespace n ON n.oid = e.extnamespace "
            "WHERE e.extname = 'vector'"
        )
    ).scalar_one()
    quoted_schema = bind.dialect.identifier_preparer.quote(vector_schema)
    # Keep application tables in public (the runtime role's default schema),
    # while making the pgvector type available as a secondary lookup schema.
    # Putting the extension schema first silently creates every unqualified
    # application table there, which later migrations and runtime queries cannot see.
    op.execute(sa.text(f"SET search_path TO public, {quoted_schema}"))
    for table in Base.metadata.sorted_tables:
        if table.name in EXISTING_TABLES:
            continue
        table.create(bind, checkfirst=True)

    # Restore the database default before Alembic updates its version table.
    op.execute("SET search_path TO DEFAULT")

    with op.batch_alter_table("repositories") as batch_op:
        batch_op.add_column(sa.Column("project_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_repositories_project_id_projects",
            "projects",
            ["project_id"],
            ["id"],
            ondelete="SET NULL",
            referent_schema="public",
        )
        batch_op.create_index("ix_repositories_project_id", ["project_id"])
        batch_op.create_index("ix_repositories_deleted_at", ["deleted_at"])

    with op.batch_alter_table("organizations") as batch_op:
        batch_op.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_organizations_deleted_at", ["deleted_at"])

    with op.batch_alter_table("workspaces") as batch_op:
        batch_op.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_workspaces_deleted_at", ["deleted_at"])


def downgrade() -> None:
    with op.batch_alter_table("workspaces") as batch_op:
        batch_op.drop_index("ix_workspaces_deleted_at")
        batch_op.drop_column("deleted_at")

    with op.batch_alter_table("organizations") as batch_op:
        batch_op.drop_index("ix_organizations_deleted_at")
        batch_op.drop_column("deleted_at")

    with op.batch_alter_table("repositories") as batch_op:
        batch_op.drop_index("ix_repositories_deleted_at")
        batch_op.drop_index("ix_repositories_project_id")
        batch_op.drop_constraint("fk_repositories_project_id_projects", type_="foreignkey")
        batch_op.drop_column("deleted_at")
        batch_op.drop_column("project_id")

    bind: Connection = op.get_bind()
    for table in reversed(Base.metadata.sorted_tables):
        if table.name in EXISTING_TABLES:
            continue
        table.drop(bind, checkfirst=True)
