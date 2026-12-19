"""Central SQLAlchemy metadata import so Alembic and session initialization discover all tables."""

from app.infrastructure.database.base import Base
from app.integrations.llm.models import LLMCallLog
from app.modules.assistant.models import (
    AssistantInteraction,
    CodeProvenanceRecord,
)
from app.modules.auth.models import (
    AuditLog,
    AuthActionToken,
    RefreshTokenSession,
    User,
)
from app.modules.candidates.models import (
    CandidatePreference,
    CandidateProfile,
    CandidateSkill,
)
from app.modules.evaluation.models import Evaluation, EvaluationEvidence
from app.modules.execution.models import ExecutionResult
from app.modules.integrity.models import IntegritySignalEvent
from app.modules.interviews.models import (
    Interview,
    InterviewQuestion,
    MediaConsent,
)
from app.modules.jd_intelligence.models import JobDescriptionPlan
from app.modules.orchestration.models import InterviewEvent
from app.modules.questions.models import (
    Question,
    QuestionVersion,
    ReferenceSolution,
    TestCase,
)
from app.modules.recruiters.models import (
    CandidateInvitation,
    Organization,
    OrganizationMember,
    RecruiterAssessment,
    ReviewerAssignment,
    ReviewerNote,
)
from app.modules.repo_workspace.models import (
    RepoAgentAction,
    RepoWorkspaceSession,
)
from app.modules.reports.models import Report, ReportShare
from app.modules.submissions.models import Submission, WorkspaceDraft
from app.modules.transcripts.models import TranscriptEntry

__all__ = [
    "Base",
    "User",
    "RefreshTokenSession",
    "AuthActionToken",
    "AuditLog",
    "CandidateProfile",
    "CandidateSkill",
    "CandidatePreference",
    "Question",
    "QuestionVersion",
    "TestCase",
    "ReferenceSolution",
    "Interview",
    "InterviewQuestion",
    "MediaConsent",
    "InterviewEvent",
    "WorkspaceDraft",
    "Submission",
    "ExecutionResult",
    "TranscriptEntry",
    "Evaluation",
    "EvaluationEvidence",
    "Report",
    "ReportShare",
    "LLMCallLog",
    "AssistantInteraction",
    "CodeProvenanceRecord",
    "Organization",
    "OrganizationMember",
    "RecruiterAssessment",
    "CandidateInvitation",
    "ReviewerNote",
    "ReviewerAssignment",
    "JobDescriptionPlan",
    "RepoWorkspaceSession",
    "RepoAgentAction",
    "IntegritySignalEvent",
]
