import json
from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBOpportunity
from app.models.schemas import Opportunity
from app.repositories.database import repo
from app.services.opportunity_discovery import OpportunityDiscoveryService

router = APIRouter()

def _to_schema(opp: DBOpportunity) -> Opportunity:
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

@router.get("", response_model=list[Opportunity])
async def list_opportunities(
    query: str | None = Query(None, description="Search query"),
    status: str | None = Query(None, description="Filter by status"),
    location: str | None = Query(None, description="Filter by location"),
    industry: str | None = Query(None, description="Filter by industry"),
    category: str | None = Query(None, description="Filter by category (Internship, Scholarship, Graduate Trainee, SIWES, Fellowship)"),
    is_remote: bool | None = Query(None, description="Remote filter"),
    undergraduate_only: bool = Query(True, description="Restrict to undergraduate internships and SIWES only (default: true)"),
    source_type: str | None = Query(None, description="Filter by source type e.g. Official Employer, Aggregator"),
    strict_recency: bool = Query(True, description="Strict 4-calendar-month recency cutoff"),
    sort_by: str = Query("newest", description="Sort order: newest, closing_soon, relevance"),
    include_live: bool = Query(True, description="Query live external opportunity feeds"),
    db: Session = Depends(get_db)
):
    # 1. Multi-disciplinary and Nigeria intelligence discovery
    discovered_opps = await OpportunityDiscoveryService.search_opportunities(
        query=query,
        location=location,
        industry=industry,
        category=category,
        strict_recency=strict_recency,
        sort_by=sort_by,
        undergraduate_only=undergraduate_only,
        limit=50
    )

    # 2. Apply source_type filter if requested
    if source_type:
        discovered_opps = [
            o for o in discovered_opps
            if o.get("source_type", "").lower() == source_type.lower()
        ]

    return [Opportunity(**item) for item in discovered_opps]

@router.get("/{opp_id}", response_model=Opportunity)
def get_opportunity(opp_id: str, db: Session = Depends(get_db)):
    # Check local db first
    opp = repo.get_opportunity(db, opp_id)
    if opp:
        return _to_schema(opp)
    
    # Check multi-disciplinary feeds
    from app.services.opportunity_discovery import NIGERIA_AND_GLOBAL_FEEDS
    for item in NIGERIA_AND_GLOBAL_FEEDS:
        if item["id"] == opp_id:
            return Opportunity(**item)
            
    raise HTTPException(status_code=404, detail="Opportunity not found")

@router.put("/{opp_id}/save", response_model=Opportunity)
def toggle_save_opportunity(opp_id: str, db: Session = Depends(get_db)):
    opp = repo.get_opportunity(db, opp_id)
    if not opp:
        # Check feeds and import if user saves it
        from app.services.opportunity_discovery import NIGERIA_AND_GLOBAL_FEEDS
        target = next((item for item in NIGERIA_AND_GLOBAL_FEEDS if item["id"] == opp_id), None)
        if target:
            new_db_opp = DBOpportunity(
                id=target["id"],
                title=target["title"],
                organization=target["organization"],
                department=target.get("department"),
                location=target["location"],
                is_remote=target.get("is_remote", False),
                industry=target["industry"],
                employment_type=target["employment_type"],
                duration=target.get("duration"),
                compensation=target.get("compensation"),
                deadline=target["deadline"],
                url=target["url"],
                description=target["description"],
                requirements_data=json.dumps(target.get("requirements", [])),
                preferred_skills_data=json.dumps(target.get("preferred_skills", [])),
                source=target.get("source", "Live Discovery Feed"),
                status="saved"
            )
            db.add(new_db_opp)
            db.commit()
            return _to_schema(new_db_opp)
        raise HTTPException(status_code=404, detail="Opportunity not found")

    opp.status = "saved" if opp.status != "saved" else "active"
    db.commit()
    return _to_schema(opp)
