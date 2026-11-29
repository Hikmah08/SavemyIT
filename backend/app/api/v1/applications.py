import json
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import ValidationError
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser, DBApplication, DBOpportunity
from app.models.schemas import Application, ApplicationAnswer, ApplicationUpdate, FormPrepResult
from app.repositories.database import repo
from app.services.application_service import ApplicationService
from app.services.approval_service import ApprovalError
from app.services.form_prep_service import FormPreparationService
from app.services.opportunity_mapping import opportunity_to_schema
from app.core.auth import get_current_user

router = APIRouter()


def _json(raw: str | None, default):
    try:
        value = json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def _to_schema(a: DBApplication, opportunity_url: str | None = None) -> Application:
    answers_list = []
    for ans in _json(a.answers_data, []):
        try:
            answers_list.append(ApplicationAnswer(**ans))
        except (TypeError, ValidationError):
            continue
    doc_ids = _json(getattr(a, "attached_document_ids_data", None), [])
    checklist_dict = _json(getattr(a, "checklist_data", None), {})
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
    merged_checklist = {
        **default_checklist,
        **{k: bool(v) for k, v in checklist_dict.items() if k != "user_approval_received"},
    }

    return Application(
        id=a.id,
        user_id=a.user_id,
        opportunity_id=a.opportunity_id,
        opportunity_title=a.opportunity_title,
        organization=a.organization,
        status=a.status,
        cover_letter=a.cover_letter or "",
        cv_version=a.cv_version or "Standard CV v1",
        cv_recommendations=_json(a.cv_recommendations_data, []),
        answers=answers_list,
        attached_document_ids=doc_ids,
        form_fields={str(k): str(v) for k, v in _json(getattr(a, "form_fields_data", None), {}).items()},
        checklist=merged_checklist,
        notes=a.notes or "",
        deadline=a.deadline or "",
        submission_date=a.submission_date,
        submission_method=getattr(a, "submission_method", None),
        opportunity_url=opportunity_url,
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
    opp_ids = {a.opportunity_id for a in apps}
    urls = dict(
        db.query(DBOpportunity.id, DBOpportunity.url).filter(DBOpportunity.id.in_(opp_ids)).all()
    ) if opp_ids else {}
    return [_to_schema(a, urls.get(a.opportunity_id)) for a in apps]


def _opportunity_url(db: Session, opportunity_id: str) -> str | None:
    row = db.query(DBOpportunity.url).filter(DBOpportunity.id == opportunity_id).first()
    return row[0] if row else None

@router.get("/prepare-form/{opportunity_id}", response_model=FormPrepResult)
def prepare_form_mapping(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    opp = repo.get_public_opportunity(db, opportunity_id)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return FormPreparationService.prepare_application_form(profile, opportunity_to_schema(opp))

@router.get("/{app_id}/form-autofill", response_model=FormPrepResult)
def autofill_application_form(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Map the user's saved profile onto this application's form fields.

    Returns proposed values only; the client merges them into the form without
    overwriting what the user already typed, and nothing is stored until saved.
    """
    a = repo.get_user_application(db, app_id, current_user.id)
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    opp = repo.get_opportunity(db, a.opportunity_id)
    if not opp:
        raise HTTPException(status_code=404, detail="The opportunity for this application is no longer available")
    return FormPreparationService.prepare_application_form(profile, opportunity_to_schema(opp))

@router.get("/{app_id}", response_model=Application)
def get_application(
    app_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    a = repo.get_user_application(db, app_id, current_user.id)
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    return _to_schema(a, _opportunity_url(db, a.opportunity_id))

@router.post("/from-opportunity/{opportunity_id}", response_model=Application)
def create_application_from_opportunity(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        app = ApplicationService.create_application_from_opportunity(db, opportunity_id, current_user.id)
    except LookupError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return _to_schema(app, _opportunity_url(db, app.opportunity_id))

@router.put("/{app_id}", response_model=Application)
def update_application(
    app_id: str,
    payload: ApplicationUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        app = ApplicationService.update_application_content(db, app_id, current_user.id, payload)
    except LookupError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    except (ApprovalError, ValueError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return _to_schema(app, _opportunity_url(db, app.opportunity_id))
