from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.recruiters.service import (
    AssessmentCreateRequest,
    CandidateInviteRequest,
    OrganizationCreateRequest,
    OrganizationMemberAddRequest,
    ReviewerAssignRequest,
    ReviewerNoteCreateRequest,
    accept_invitation_and_start_session,
    add_organization_member,
    add_reviewer_note,
    assign_independent_reviewer,
    compare_assessment_candidates,
    create_assessment,
    create_organization,
    export_organization_audit_logs,
    get_organization_analytics_and_audit,
    get_sso_and_ats_integration_spec,
    invite_candidate_to_assessment,
    list_assessment_templates,
    list_my_organizations,
    list_organization_assessments,
)

router = APIRouter(prefix="/recruiters", tags=["recruiters"])


@router.get("/templates")
def get_role_templates(
    _current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return list_assessment_templates()


@router.post("/organizations", status_code=status.HTTP_201_CREATED)
def create_org(
    payload: OrganizationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return create_organization(db, current_user, payload)


@router.get("/organizations")
def list_orgs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return list_my_organizations(db, current_user)


@router.post("/organizations/{org_id}/members", status_code=status.HTTP_201_CREATED)
def upsert_org_member(
    org_id: str,
    payload: OrganizationMemberAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return add_organization_member(db, current_user, org_id, payload)


@router.get("/organizations/{org_id}/analytics")
def org_analytics(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_organization_analytics_and_audit(db, current_user, org_id)


@router.get("/organizations/{org_id}/audit-export")
def export_org_audits(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return export_organization_audit_logs(db, current_user, org_id)


@router.get("/organizations/{org_id}/integrations")
def get_org_integrations(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_sso_and_ats_integration_spec(db, current_user, org_id)


@router.post("/organizations/{org_id}/assessments", status_code=status.HTTP_201_CREATED)
def create_org_assessment(
    org_id: str,
    payload: AssessmentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return create_assessment(db, current_user, org_id, payload)


@router.get("/organizations/{org_id}/assessments")
def get_org_assessments(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return list_organization_assessments(db, current_user, org_id)


@router.post("/assessments/{assessment_id}/invitations", status_code=status.HTTP_201_CREATED)
def create_invitation(
    assessment_id: str,
    payload: CandidateInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return invite_candidate_to_assessment(db, current_user, assessment_id, payload)


@router.post("/invitations/{invite_token}/accept", status_code=status.HTTP_201_CREATED)
def accept_invitation(
    invite_token: str,
    language: Literal["python", "javascript", "java", "cpp"] = Query(default="python"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return accept_invitation_and_start_session(db, current_user, invite_token, programming_language=language)


@router.get("/assessments/{assessment_id}/comparison")
def compare_candidates(
    assessment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compare_assessment_candidates(db, current_user, assessment_id)


@router.post("/interviews/{interview_id}/assign-reviewer", status_code=status.HTTP_201_CREATED)
def post_assign_reviewer(
    interview_id: str,
    payload: ReviewerAssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return assign_independent_reviewer(db, current_user, interview_id, payload)


@router.post("/interviews/{interview_id}/notes", status_code=status.HTTP_201_CREATED)
def post_reviewer_note(
    interview_id: str,
    payload: ReviewerNoteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return add_reviewer_note(db, current_user, interview_id, payload)
