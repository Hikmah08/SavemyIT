from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import MatchResult
from app.services.opportunity_mapping import opportunity_to_schema
from app.repositories.database import repo
from app.services.matching import MatchingEngine
from app.core.auth import get_current_user

router = APIRouter()

_to_opp_schema = opportunity_to_schema

@router.get("/{opportunity_id}", response_model=MatchResult)
def get_opportunity_match(
    opportunity_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    opp_schema = None
    opp = repo.get_public_opportunity(db, opportunity_id)
    if opp:
        opp_schema = _to_opp_schema(opp)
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
