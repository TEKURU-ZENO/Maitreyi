from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.benchmarks.research_validation import (
    run_human_agreement_and_archetype_research_suite,
)
from app.core.middleware import metrics_registry
from app.infrastructure.database.session import get_db
from app.integrations.llm.client import get_public_llm_status
from app.integrations.llm.models import LLMCallLog
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.execution.service import get_execution_health
from app.modules.interviews.models import Interview
from app.modules.submissions.models import Submission

router = APIRouter(prefix="/observability", tags=["observability"])
prometheus_router = APIRouter(tags=["observability"])


@router.get("/health")
def deep_healthcheck(db: Session = Depends(get_db)) -> dict[str, Any]:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    exec_health = get_execution_health()
    llm_status = get_public_llm_status()
    return {
        "status": "ok" if db_ok else "degraded",
        "database_connected": db_ok,
        "execution": exec_health.model_dump(),
        "llm": llm_status,
    }


@router.get("/llm-status")
def read_llm_status(refresh: bool = False) -> dict[str, Any]:
    """Exposes active AI provider tier (Cloud OpenAI/Gemini/Groq/Kimi, Local Ollama Qwen/Kimi, or Heuristic fallback)."""
    return get_public_llm_status(force_refresh=refresh)


@router.post("/research-validation")
def execute_research_validation(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Runs the 3-rater expert human panel agreement, fairness, calibration, and Candidate A/B/C study."""
    return run_human_agreement_and_archetype_research_suite(db)


@router.get("/metrics")
def platform_metrics(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    total_interviews = db.scalar(select(func.count()).select_from(Interview)) or 0
    completed_interviews = (
        db.scalar(select(func.count()).select_from(Interview).where(Interview.status == "COMPLETED")) or 0
    )
    total_submissions = db.scalar(select(func.count()).select_from(Submission)) or 0
    llm_calls = db.scalar(select(func.count()).select_from(LLMCallLog)) or 0
    total_prompt_tokens = db.scalar(select(func.sum(LLMCallLog.prompt_tokens))) or 0
    total_completion_tokens = db.scalar(select(func.sum(LLMCallLog.completion_tokens))) or 0
    total_cost_usd = db.scalar(select(func.sum(LLMCallLog.estimated_cost_usd))) or 0.0
    avg_llm_latency = db.scalar(select(func.avg(LLMCallLog.latency_ms))) or 0.0

    return {
        "in_process": metrics_registry.snapshot(),
        "database_aggregates": {
            "total_interviews": int(total_interviews),
            "completed_interviews": int(completed_interviews),
            "completion_rate_pct": round((completed_interviews / total_interviews) * 100.0, 1)
            if total_interviews
            else 0.0,
            "total_submissions": int(total_submissions),
            "llm_calls": int(llm_calls),
            "llm_total_tokens": int(total_prompt_tokens) + int(total_completion_tokens),
            "llm_estimated_cost_usd": round(float(total_cost_usd), 6),
            "llm_avg_latency_ms": round(float(avg_llm_latency), 2),
        },
    }


@prometheus_router.get("/metrics")
def prometheus_metrics() -> PlainTextResponse:
    return PlainTextResponse(
        content=metrics_registry.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
