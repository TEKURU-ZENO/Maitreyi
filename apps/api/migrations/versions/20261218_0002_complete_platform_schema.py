"""Complete MAITREYI 12-phase platform schema expansion

Revision ID: 20261218_0002
Revises: 20261218_0001
Create Date: 2026-12-18 13:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from app.infrastructure.database.models import Base

revision: str = "20261218_0002"
down_revision: Union[str, None] = "20261218_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_col_if_missing(inspector, table_name: str, column: sa.Column) -> None:
    existing = {c["name"] for c in inspector.get_columns(table_name)}
    if column.name not in existing:
        op.add_column(table_name, column)


def upgrade() -> None:
    bind = op.get_bind()
    # Create any newly added tables idempotently
    Base.metadata.create_all(bind=bind)

    inspector = inspect(bind)

    # Incremental column migrations for pre-existing Sprint 1 databases
    _add_col_if_missing(inspector, "users", sa.Column("role", sa.String(24), nullable=False, server_default="candidate"))
    _add_col_if_missing(inspector, "users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))

    _add_col_if_missing(inspector, "questions", sa.Column("review_status", sa.String(24), nullable=False, server_default="APPROVED"))
    _add_col_if_missing(inspector, "question_versions", sa.Column("interview_types", sa.JSON(), nullable=False, server_default='["DSA"]'))
    _add_col_if_missing(inspector, "question_versions", sa.Column("source_attribution", sa.String(200), nullable=False, server_default="MAITREYI Verified Problem Bank"))
    _add_col_if_missing(inspector, "question_versions", sa.Column("license_spdx", sa.String(48), nullable=False, server_default="CC-BY-4.0"))
    _add_col_if_missing(inspector, "question_versions", sa.Column("quality_score", sa.Float(), nullable=False, server_default="95.0"))

    _add_col_if_missing(inspector, "interviews", sa.Column("assessment_id", sa.String(36), nullable=True))
    _add_col_if_missing(inspector, "interviews", sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True))
    _add_col_if_missing(inspector, "interviews", sa.Column("total_paused_seconds", sa.Integer(), nullable=False, server_default="0"))

    _add_col_if_missing(inspector, "interview_questions", sa.Column("allocated_seconds", sa.Integer(), nullable=False, server_default="900"))
    _add_col_if_missing(inspector, "interview_questions", sa.Column("time_spent_seconds", sa.Integer(), nullable=False, server_default="0"))
    _add_col_if_missing(inspector, "interview_questions", sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"))
    _add_col_if_missing(inspector, "interview_questions", sa.Column("skipped", sa.Boolean(), nullable=False, server_default=sa.false()))
    _add_col_if_missing(inspector, "interview_questions", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    _add_col_if_missing(inspector, "interview_questions", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))

    _add_col_if_missing(inspector, "interview_events", sa.Column("schema_version", sa.String(16), nullable=False, server_default="1.0"))
    _add_col_if_missing(inspector, "interview_events", sa.Column("idempotency_key", sa.String(128), nullable=True))
    _add_col_if_missing(inspector, "interview_events", sa.Column("prev_hash", sa.String(64), nullable=True))
    _add_col_if_missing(inspector, "interview_events", sa.Column("event_hash", sa.String(64), nullable=False, server_default=""))

    _add_col_if_missing(inspector, "transcripts", sa.Column("execution_result_id", sa.String(36), nullable=True))
    _add_col_if_missing(inspector, "transcripts", sa.Column("event_id", sa.String(36), nullable=True))
    _add_col_if_missing(inspector, "transcripts", sa.Column("probe_intent", sa.String(64), nullable=True))
    _add_col_if_missing(inspector, "transcripts", sa.Column("content_hash", sa.String(64), nullable=False, server_default=""))

    _add_col_if_missing(inspector, "evaluations", sa.Column("deterministic_score", sa.Float(), nullable=False, server_default="0.0"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("reasoning_score", sa.Float(), nullable=False, server_default="0.0"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("communication_score", sa.Float(), nullable=False, server_default="0.0"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("assisted_ratio", sa.Float(), nullable=False, server_default="0.0"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("contradictory_evidence", sa.JSON(), nullable=False, server_default="[]"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("strengths", sa.JSON(), nullable=False, server_default="[]"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("weaknesses", sa.JSON(), nullable=False, server_default="[]"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("recommendations", sa.JSON(), nullable=False, server_default="[]"))
    _add_col_if_missing(inspector, "evaluations", sa.Column("is_overridden", sa.Boolean(), nullable=False, server_default=sa.false()))
    _add_col_if_missing(inspector, "evaluations", sa.Column("original_snapshot", sa.JSON(), nullable=True))
    _add_col_if_missing(inspector, "evaluations", sa.Column("override_reviewer_id", sa.String(36), nullable=True))
    _add_col_if_missing(inspector, "evaluations", sa.Column("override_notes", sa.Text(), nullable=True))

    _add_col_if_missing(inspector, "evaluation_evidence", sa.Column("quote", sa.Text(), nullable=True))
    _add_col_if_missing(inspector, "reports", sa.Column("integrity_sha256", sa.String(64), nullable=False, server_default=""))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    phase2_tables = [
        "reviewer_notes",
        "candidate_invitations",
        "recruiter_assessments",
        "organization_members",
        "organizations",
        "code_provenance_records",
        "assistant_interactions",
        "llm_call_logs",
        "report_shares",
        "media_consents",
        "audit_logs",
        "auth_action_tokens",
        "auth_sessions",
    ]
    for tbl in phase2_tables:
        if tbl in existing_tables:
            op.drop_table(tbl)
