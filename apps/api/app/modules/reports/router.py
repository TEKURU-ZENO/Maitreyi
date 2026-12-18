from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.reports.service import (
    ReportResponse,
    ShareReportCreateRequest,
    ShareReportResponse,
    create_shareable_report_link,
    export_report_pdf,
    generate_or_get_report,
    read_shared_report,
    revoke_shareable_report_link,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/shared/{share_token}", response_model=ReportResponse)
def get_public_shared_report(
    share_token: str,
    db: Session = Depends(get_db),
) -> ReportResponse:
    return read_shared_report(db, share_token)


@router.delete("/share/{share_token}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report_share(
    share_token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    revoke_shareable_report_link(db, current_user, share_token)


@router.get("/{interview_id}", response_model=ReportResponse)
def get_report(
    interview_id: str,
    regenerate: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportResponse:
    return generate_or_get_report(db, current_user, interview_id, regenerate=regenerate)


@router.get("/{interview_id}/export.json")
def export_json_report(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rep = generate_or_get_report(db, current_user, interview_id)
    return {
        "report_id": rep.id,
        "report_version": rep.report_version,
        "integrity_sha256": rep.integrity_sha256,
        **rep.payload,
    }


@router.get("/{interview_id}/export.pdf")
def export_pdf_report(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes = export_report_pdf(db, current_user, interview_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="maitreyi-report-{interview_id[:8]}.pdf"'
        },
    )


@router.post("/{interview_id}/share", response_model=ShareReportResponse, status_code=status.HTTP_201_CREATED)
def share_report(
    interview_id: str,
    payload: ShareReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareReportResponse:
    return create_shareable_report_link(db, current_user, interview_id, payload)
