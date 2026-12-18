from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.candidates.router import router as candidates_router
from app.modules.execution.router import router as execution_router
from app.modules.interviews.router import router as interviews_router
from app.modules.questions.router import router as questions_router
from app.modules.submissions.router import router as submissions_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(candidates_router)
api_v1_router.include_router(questions_router)
api_v1_router.include_router(interviews_router)
api_v1_router.include_router(submissions_router)
api_v1_router.include_router(execution_router)
