"""Central SQLAlchemy metadata import so Alembic and session initialization discover all tables."""

from app.infrastructure.database.base import Base
from app.modules.auth.models import User
from app.modules.candidates.models import (
    CandidatePreference,
    CandidateProfile,
    CandidateSkill,
)
from app.modules.evaluation.models import Evaluation, EvaluationEvidence
from app.modules.execution.models import ExecutionResult
from app.modules.interviews.models import Interview, InterviewQuestion
from app.modules.orchestration.models import InterviewEvent
from app.modules.questions.models import (
    Question,
    QuestionVersion,
    ReferenceSolution,
    TestCase,
)
from app.modules.reports.models import Report
from app.modules.submissions.models import Submission, WorkspaceDraft
from app.modules.transcripts.models import TranscriptEntry

__all__ = [
    "Base",
    "User",
    "CandidateProfile",
    "CandidateSkill",
    "CandidatePreference",
    "Question",
    "QuestionVersion",
    "TestCase",
    "ReferenceSolution",
    "Interview",
    "InterviewQuestion",
    "InterviewEvent",
    "WorkspaceDraft",
    "Submission",
    "ExecutionResult",
    "TranscriptEntry",
    "Evaluation",
    "EvaluationEvidence",
    "Report",
]
