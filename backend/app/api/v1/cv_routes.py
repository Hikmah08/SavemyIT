from fastapi import APIRouter, HTTPException, Depends
from typing import Any
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import FullProfile
from app.repositories.database import repo
from app.services.ai_service import AIService
from app.core.auth import get_current_user

router = APIRouter()

@router.get("/status")
def get_ai_status(current_user: DBUser = Depends(get_current_user)):
    return {
        "is_configured": AIService.is_ai_configured(),
        "provider": AIService.get_provider_name(),
        "features": [
            "Truthful Professional Summary Generation",
            "Internship-Specific CV Tailoring & Section Prioritization",
            "Application Question Suggested Responses with Provenance",
            "Deterministic Offline Fallback Engine"
        ]
    }

@router.post("/generate-summary")
def generate_summary(
    payload: dict[str, Any],
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    tone = payload.get("tone", "balanced")
    return AIService.generate_professional_summary(profile.model_dump(), tone=tone)

@router.post("/tailor-cv/{opportunity_id}")
def tailor_cv(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    from app.services.opportunity_discovery import NIGERIA_AND_GLOBAL_FEEDS
    opp = next((o for o in NIGERIA_AND_GLOBAL_FEEDS if o["id"] == opportunity_id), None)
    if not opp:
        db_opp = repo.get_opportunity(db, opportunity_id)
        if db_opp:
            from app.api.v1.opportunities import _to_schema
            opp = _to_schema(db_opp).model_dump()
    if not opp:
        raise HTTPException(status_code=404, detail="Target opportunity not found")

    return AIService.tailor_cv_for_opportunity(profile.model_dump(), opp)

@router.post("/suggest-answer")
def suggest_answer(
    payload: dict[str, Any],
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = payload.get("question")
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")
    opp_dict = payload.get("opportunity") or {}

    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    return AIService.generate_question_response(question, profile.model_dump(), opp_dict)
