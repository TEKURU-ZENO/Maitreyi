from sqlalchemy import Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class ExecutionResult(Base, TimestampMixin):
    __tablename__ = "execution_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    submission_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("submissions.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    public_passed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    public_total_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hidden_passed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hidden_total_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runtime_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    memory_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stdout: Mapped[str | None] = mapped_column(Text, nullable=True)
    stderr: Mapped[str | None] = mapped_column(Text, nullable=True)
    compile_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    test_case_results: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)

    submission = relationship("Submission", back_populates="execution_result")
