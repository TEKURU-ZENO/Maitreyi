from fastapi import APIRouter

from app.modules.assistant.router import router as assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.candidates.router import router as candidates_router
from app.modules.demo.router import router as demo_router
from app.modules.evaluation.router import router as evaluation_router
from app.modules.execution.router import router as execution_router
from app.modules.integrity.router import router as integrity_router
from app.modules.interviewer.router import router as interviewer_router
from app.modules.interviews.router import router as interviews_router
from app.modules.jd_intelligence.router import router as jd_router
from app.modules.observability.router import router as observability_router
from app.modules.questions.router import router as questions_router
from app.modules.recruiters.router import router as recruiters_router
from app.modules.repo_workspace.router import router as repo_workspace_router
from app.modules.reports.router import router as reports_router
from app.modules.submissions.router import router as submissions_router
from app.modules.transcripts.router import router as transcripts_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(demo_router)
api_v1_router.include_router(candidates_router)
api_v1_router.include_router(questions_router)
api_v1_router.include_router(interviews_router)
api_v1_router.include_router(submissions_router)
api_v1_router.include_router(execution_router)
api_v1_router.include_router(transcripts_router)
api_v1_router.include_router(interviewer_router)
api_v1_router.include_router(evaluation_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(assistant_router)
api_v1_router.include_router(recruiters_router)
api_v1_router.include_router(jd_router)
api_v1_router.include_router(repo_workspace_router)
api_v1_router.include_router(integrity_router)
api_v1_router.include_router(observability_router)
