from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import GenerateSummaryRequest, SuggestAnswerRequest
from app.repositories.database import repo
from app.services.opportunity_mapping import opportunity_to_schema
from app.services.ai_service import AIService
from app.core.auth import get_current_user

router = APIRouter()

@router.get("/status")
def get_ai_status(current_user: DBUser = Depends(get_current_user)):
    return {
        "is_configured": AIService.is_ai_configured(),
        "provider": AIService.get_provider_name(),
        "engine": "deterministic_rules",
        "uses_external_ai": False,
        "features": [
            "Profile-based summary assembled from saved profile fields",
            "Rule-based CV tailoring recommendations (skill-tag comparison, project ordering)",
            "Application answer suggestions drawn from your Reusable Application Vault",
        ]
    }

@router.post("/generate-summary")
def generate_summary(
    payload: GenerateSummaryRequest,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return AIService.generate_professional_summary(profile.model_dump(), tone=payload.tone)

@router.post("/tailor-cv/{opportunity_id}")
def tailor_cv(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    db_opp = repo.get_public_opportunity(db, opportunity_id)
    if not db_opp:
        raise HTTPException(status_code=404, detail="Target opportunity not found")
    opp = opportunity_to_schema(db_opp).model_dump()

    return AIService.tailor_cv_for_opportunity(profile.model_dump(), opp)

@router.post("/suggest-answer")
def suggest_answer(
    payload: SuggestAnswerRequest,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")
    if payload.opportunity_id:
        db_opp = repo.get_public_opportunity(db, payload.opportunity_id)
        if not db_opp:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        opp_dict = {"organization": db_opp.organization, "title": db_opp.title, "industry": db_opp.industry}
    else:
        supplied = payload.opportunity or {}
        opp_dict = {
            key: str(supplied[key])[:200]
            for key in ("organization", "title", "industry")
            if isinstance(supplied.get(key), (str, int, float))
        }

    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    return AIService.generate_question_response(question, profile.model_dump(), opp_dict)
