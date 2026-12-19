from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.jd_intelligence.service import (
    JDAnalyzeRequest,
    JDPlanUpdateRequest,
    analyze_job_description,
    approve_jd_plan,
    launch_or_publish_jd_plan,
    list_jd_plans,
    run_jd_extraction_benchmark,
    update_jd_plan,
)

router = APIRouter(prefix="/jd", tags=["jd-intelligence"])


@router.post("/analyze", status_code=status.HTTP_201_CREATED)
def analyze_jd(
    payload: JDAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return analyze_job_description(db, current_user, payload)


@router.get("/plans")
def get_my_jd_plans(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return list_jd_plans(db, current_user)


@router.patch("/plans/{plan_id}")
def edit_jd_plan(
    plan_id: str,
    payload: JDPlanUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return update_jd_plan(db, current_user, plan_id, payload)


@router.post("/plans/{plan_id}/approve")
def post_approve_jd_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return approve_jd_plan(db, current_user, plan_id)


@router.post("/plans/{plan_id}/publish")
def publish_or_launch_plan(
    plan_id: str,
    organization_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return launch_or_publish_jd_plan(db, current_user, plan_id, publish_to_org_id=organization_id)


@router.post("/benchmark")
def post_run_jd_benchmark(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return run_jd_extraction_benchmark(db, current_user)
