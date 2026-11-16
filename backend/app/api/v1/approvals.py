from fastapi import APIRouter, HTTPException, Body, Depends
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser, DBApprovalRecord
from app.services.approval_service import ApprovalSafetyService
from app.core.auth import get_current_user

router = APIRouter()

@router.post("/{app_id}/approve")
def approve_application(
    app_id: str,
    confirmed: bool = Body(..., embed=True),
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        result = ApprovalSafetyService.approve_application(db, app_id, current_user.id, confirmed)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{app_id}/submit")
def submit_application(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        result = ApprovalSafetyService.verify_and_submit(db, app_id, current_user.id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{app_id}/records")
def get_approval_records(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    records = db.query(DBApprovalRecord).filter(
        DBApprovalRecord.application_id == app_id,
        DBApprovalRecord.user_id == current_user.id
    ).all()
    return records
