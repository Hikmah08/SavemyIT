import json
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import MatchResult, Opportunity
from app.repositories.database import repo
from app.services.matching import MatchingEngine
from app.core.auth import get_current_user

router = APIRouter()

def _to_opp_schema(opp) -> Opportunity:
    return Opportunity(
        id=opp.id,
        title=opp.title,
        organization=opp.organization,
        department=opp.department,
        location=opp.location,
        is_remote=opp.is_remote,
        industry=opp.industry,
        employment_type=opp.employment_type,
        duration=opp.duration,
        compensation=opp.compensation,
        deadline=opp.deadline,
        url=opp.url,
        description=opp.description,
        requirements=json.loads(opp.requirements_data or "[]"),
        preferred_skills=json.loads(opp.preferred_skills_data or "[]"),
        source=opp.source,
        status=opp.status,
        created_at=opp.created_at
    )

@router.get("/{opportunity_id}", response_model=MatchResult)
def get_opportunity_match(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    opp_schema = None
    opp = repo.get_opportunity(db, opportunity_id)
    if opp:
        opp_schema = _to_opp_schema(opp)
    else:
        from app.services.opportunity_discovery import NIGERIA_AND_GLOBAL_FEEDS
        target = next((item for item in NIGERIA_AND_GLOBAL_FEEDS if item["id"] == opportunity_id), None)
        if target:
            opp_schema = Opportunity(**target)

    if not opp_schema:
        raise HTTPException(status_code=404, detail="Opportunity not found")
        
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    return MatchingEngine.calculate_match(profile, opp_schema)

@router.get("", response_model=list[MatchResult])
def get_all_matches(
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    opps = repo.get_opportunities(db)
    return [MatchingEngine.calculate_match(profile, _to_opp_schema(opp)) for opp in opps]
