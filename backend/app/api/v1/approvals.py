from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.rate_limit import client_ip
from app.models.db_models import DBApplication, DBApprovalRecord, DBUser, get_db
from app.models.schemas import ApprovalRecord, ApprovalRequest
from app.services.approval_service import ApprovalConflict, ApprovalError, ApprovalSafetyService

router = APIRouter()


def _raise_for(exc: Exception) -> None:
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.") from exc
    if isinstance(exc, ApprovalConflict):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{app_id}/approve")
def approve_application(
    app_id: str,
    payload: ApprovalRequest,
    request: Request,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return ApprovalSafetyService.approve_application(
            db, app_id, current_user.id, payload.confirmed, payload.content_hash,
            approver_ip=client_ip(request),
        )
    except (LookupError, ApprovalError) as exc:
        _raise_for(exc)


@router.post("/{app_id}/submit")
def submit_application(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record that the user submitted the approved version via the employer's channel."""
    try:
        return ApprovalSafetyService.verify_and_submit(db, app_id, current_user.id)
    except (LookupError, ApprovalError) as exc:
        _raise_for(exc)


@router.get("/{app_id}/records", response_model=list[ApprovalRecord])
def get_approval_records(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owned = db.query(DBApplication.id).filter(
        DBApplication.id == app_id, DBApplication.user_id == current_user.id
    ).first()
    if not owned:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    return (
        db.query(DBApprovalRecord)
        .filter(DBApprovalRecord.application_id == app_id, DBApprovalRecord.user_id == current_user.id)
        .order_by(DBApprovalRecord.approved_at.asc())
        .all()
    )
