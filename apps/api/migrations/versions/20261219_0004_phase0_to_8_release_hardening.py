"""Phase 0-8 release hardening: optimistic repo concurrency, JD ontology evidence, observed/inferred 6-intelligence records, telemetry trust classification, and independent reviewer assignments

Revision ID: 20261219_0004
Revises: 20261218_0003
Create Date: 2026-12-19 10:05:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from app.infrastructure.database.models import Base

revision: str = "20261219_0004"
down_revision: Union[str, None] = "20261218_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_col_if_missing(inspector, table_name: str, column: sa.Column) -> None:
    if table_name not in set(inspector.get_table_names()):
        return
    existing = {c["name"] for c in inspector.get_columns(table_name)}
    if column.name not in existing:
        op.add_column(table_name, column)


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    inspector = inspect(bind)

    # repo_agent_actions optimistic concurrency & attribution
    _add_col_if_missing(inspector, "repo_agent_actions", sa.Column("base_file_sha256", sa.String(64), nullable=False, server_default=""))
    _add_col_if_missing(inspector, "repo_agent_actions", sa.Column("base_commit_sha", sa.String(64), nullable=False, server_default=""))
    _add_col_if_missing(inspector, "repo_agent_actions", sa.Column("proposed_file_sha256", sa.String(64), nullable=False, server_default=""))
    _add_col_if_missing(inspector, "repo_agent_actions", sa.Column("ai_attribution", sa.JSON(), nullable=False, server_default="{}"))

    # jd_interview_plans ontology evidence, coverage, approval & attribution
    _add_col_if_missing(inspector, "jd_interview_plans", sa.Column("competency_evidence", sa.JSON(), nullable=False, server_default="[]"))
    _add_col_if_missing(inspector, "jd_interview_plans", sa.Column("competency_coverage", sa.JSON(), nullable=False, server_default="{}"))
    _add_col_if_missing(inspector, "jd_interview_plans", sa.Column("responsibilities", sa.JSON(), nullable=False, server_default="[]"))
    _add_col_if_missing(inspector, "jd_interview_plans", sa.Column("approved_by_user_id", sa.String(36), nullable=True))
    _add_col_if_missing(inspector, "jd_interview_plans", sa.Column("ai_attribution", sa.JSON(), nullable=False, server_default="{}"))

    # integrity_events origin, trust_level, sequence & skew detection
    _add_col_if_missing(inspector, "integrity_events", sa.Column("origin", sa.String(32), nullable=False, server_default="client_browser_untrusted"))
    _add_col_if_missing(inspector, "integrity_events", sa.Column("trust_level", sa.String(36), nullable=False, server_default="UNVERIFIED_CLIENT_TELEMETRY"))
    _add_col_if_missing(inspector, "integrity_events", sa.Column("client_sequence", sa.Integer(), nullable=True))
    _add_col_if_missing(inspector, "integrity_events", sa.Column("anomaly_flag", sa.String(64), nullable=True))

    # evaluations observed/inferred intelligence evidence, separated deterministic vs model judgments & attribution
    _add_col_if_missing(inspector, "evaluations", sa.Column("intelligence_evidence", sa.JSON(), nullable=False, server_default="{}"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("deterministic_metrics", sa.JSON(), nullable=False, server_default="{}"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("model_judgments", sa.JSON(), nullable=False, server_default="{}"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("ai_attribution", sa.JSON(), nullable=False, server_default="{}"))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "reviewer_assignments" in existing_tables:
        op.drop_table("reviewer_assignments")
