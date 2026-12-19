from sqlalchemy import ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class RepoWorkspaceSession(Base, TimestampMixin):
    """Isolated Git repository-based multi-file development environment with line-level AI vs human provenance (Phase C)."""

    __tablename__ = "repo_workspace_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interview_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    template_slug: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    workspace_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    initial_commit_sha: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    latest_commit_sha: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    latest_test_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    provenance_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class RepoAgentAction(Base, TimestampMixin):
    """Audit trail of agentic repository task planning, file patches, diffs, approvals, and rollbacks."""

    __tablename__ = "repo_agent_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("repo_workspace_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    plan_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    target_file: Mapped[str] = mapped_column(String(240), nullable=False)
    proposed_content: Mapped[str] = mapped_column(Text, nullable=False)
    previous_content: Mapped[str] = mapped_column(Text, nullable=False)
    unified_diff: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)
    base_file_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    base_commit_sha: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    proposed_file_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    ai_attribution: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
