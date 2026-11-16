import json
from fastapi import APIRouter, HTTPException, Depends
from typing import Any
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser, DBApplication
from app.models.schemas import Application, ApplicationAnswer, FormPrepResult
from app.repositories.database import repo
from app.services.application_service import ApplicationService
from app.services.form_prep_service import FormPreparationService
from app.core.auth import get_current_user

router = APIRouter()

def _to_schema(a: DBApplication) -> Application:
    answers_list = [ApplicationAnswer(**ans) for ans in json.loads(a.answers_data or "[]")]
    doc_ids = json.loads(getattr(a, "attached_document_ids_data", "[]") or "[]")
    checklist_dict = json.loads(getattr(a, "checklist_data", "{}") or "{}")
    default_checklist = {
        "opportunity_reviewed": True,
        "eligibility_checked": False,
        "profile_completed": False,
        "cv_selected": True,
        "cv_tailored": False,
        "cover_letter_prepared": True,
        "supporting_documents_attached": len(doc_ids) > 0,
        "questions_completed": len(answers_list) > 0,
        "deadline_checked": True,
        "final_review_completed": False,
        "user_approval_received": a.is_approved
    }
    merged_checklist = {**default_checklist, **checklist_dict}

    return Application(
        id=a.id,
        user_id=a.user_id,
        opportunity_id=a.opportunity_id,
        opportunity_title=a.opportunity_title,
        organization=a.organization,
        status=a.status,
        cover_letter=a.cover_letter or "",
        cv_version=a.cv_version or "Standard CV v1",
        cv_recommendations=json.loads(a.cv_recommendations_data or "[]"),
        answers=answers_list,
        attached_document_ids=doc_ids,
        checklist=merged_checklist,
        notes=a.notes or "",
        deadline=a.deadline or "",
        submission_date=a.submission_date,
        interview_date=a.interview_date,
        version=a.version,
        content_hash=a.content_hash,
        is_approved=a.is_approved,
        approved_hash=a.approved_hash,
        approved_at=a.approved_at
    )

@router.get("", response_model=list[Application])
def list_applications(
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    apps = repo.get_user_applications(db, current_user.id)
    return [_to_schema(a) for a in apps]

@router.get("/prepare-form/{opportunity_id}", response_model=FormPrepResult)
def prepare_form_mapping(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    opp_dict = None
    opp = repo.get_opportunity(db, opportunity_id)
    if opp:
        from app.api.v1.opportunities import _to_schema as _to_opp_schema
        opp_schema = _to_opp_schema(opp)
    else:
        from app.services.opportunity_discovery import NIGERIA_AND_GLOBAL_FEEDS
        target = next((item for item in NIGERIA_AND_GLOBAL_FEEDS if item["id"] == opportunity_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        from app.models.schemas import Opportunity
        opp_schema = Opportunity(**target)
        
    return FormPreparationService.prepare_application_form(profile, opp_schema)

@router.get("/{app_id}", response_model=Application)
def get_application(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    a = repo.get_user_application(db, app_id, current_user.id)
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    return _to_schema(a)

@router.post("/from-opportunity/{opportunity_id}", response_model=Application)
def create_application_from_opportunity(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        app = ApplicationService.create_application_from_opportunity(db, opportunity_id, current_user.id)
        return _to_schema(app)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{app_id}", response_model=Application)
def update_application(
    app_id: str,
    payload: dict[str, Any],
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        app = ApplicationService.update_application_content(db, app_id, current_user.id, payload)
        return _to_schema(app)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
