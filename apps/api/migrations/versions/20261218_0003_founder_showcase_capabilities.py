"""Founder Showcase capabilities: JD Intelligence, Repo Workspaces, Integrity Signals, 6-Intelligence Dimensions

Revision ID: 20261218_0003
Revises: 20261218_0002
Create Date: 2026-12-18 17:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from app.infrastructure.database.models import Base

revision: str = "20261218_0003"
down_revision: Union[str, None] = "20261218_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_col_if_missing(inspector, table_name: str, column: sa.Column) -> None:
    existing = {c["name"] for c in inspector.get_columns(table_name)}
    if column.name not in existing:
        op.add_column(table_name, column)


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    inspector = inspect(bind)
    _add_col_if_missing(
        inspector,
        "evaluations",
        sa.Column("intelligence_dimensions", sa.JSON(), nullable=False, server_default="{}"),
    )
    _add_col_if_missing(
        inspector,
        "evaluations",
        sa.Column("candidate_archetype", sa.String(64), nullable=False, server_default="UNCLASSIFIED"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    for tbl in (
        "integrity_events",
        "repo_agent_actions",
        "repo_workspace_sessions",
        "jd_interview_plans",
    ):
        if tbl in existing_tables:
            op.drop_table(tbl)
