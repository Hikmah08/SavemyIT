import json
from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBOpportunity
from app.models.schemas import Opportunity
from app.repositories.database import repo
from app.services.opportunity_discovery import (
    OpportunityDiscoveryService,
    calculate_four_month_cutoff,
    get_current_lagos_time,
)

router = APIRouter()

def _to_schema(opp: DBOpportunity) -> Opportunity:
    return Opportunity(
        id=opp.id,
        title=opp.title,
        organization=opp.organization,
        department=opp.department,
        location=opp.location,
        country=opp.country or "Not specified by source",
        is_remote=opp.is_remote,
        industry=opp.industry,
        category=opp.category or "Opportunity",
        employment_type=opp.employment_type,
        duration=opp.duration,
        compensation=opp.compensation,
        publication_date=opp.publication_date,
        deadline=opp.deadline,
        url=opp.url,
        description=opp.description,
        requirements=json.loads(opp.requirements_data or "[]"),
        preferred_skills=json.loads(opp.preferred_skills_data or "[]"),
        eligible_levels=json.loads(opp.eligible_levels_data or "[]"),
        source=opp.source,
        source_type=opp.source_type or "External job board",
        verified=opp.verified,
        status=opp.status,
        created_at=opp.created_at
    )

@router.get("", response_model=list[Opportunity])
async def list_opportunities(
    query: str | None = Query(None, description="Search query"),
    status: str | None = Query(None, description="Filter by status"),
    location: str | None = Query(None, description="Filter by location"),
    industry: str | None = Query(None, description="Filter by industry"),
    category: str | None = Query(None, description="Filter by the source listing category"),
    is_remote: bool | None = Query(None, description="Remote filter"),
    undergraduate_only: bool = Query(True, description="Show internship/student-related listings; eligibility must be confirmed at the source"),
    source_type: str | None = Query(None, description="Filter by source type"),
    strict_recency: bool = Query(True, description="Strict 4-calendar-month recency cutoff"),
    sort_by: str = Query("newest", description="Sort order: newest, closing_soon, relevance"),
    include_live: bool = Query(True, description="Query live external opportunity feeds"),
    db: Session = Depends(get_db)
):
    discovered_opps = []
    if include_live:
        discovered_opps = await OpportunityDiscoveryService.search_opportunities(
            query=query,
            location=location,
            industry=industry,
            category=category,
            source_type=source_type,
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
    if is_remote is not None:
        discovered_opps = [o for o in discovered_opps if o.get("is_remote", False) is is_remote]

    repo.upsert_discovered_opportunities(db, discovered_opps)
    by_id = {item["id"]: item for item in discovered_opps}
    cutoff = calculate_four_month_cutoff(get_current_lagos_time()).strftime("%Y-%m-%d")
    for stored in repo.get_opportunities(db):
        item = _to_schema(stored).model_dump(mode="json")
        if strict_recency and (not item["publication_date"] or item["publication_date"] < cutoff):
            continue
        if undergraduate_only and item["category"].lower() not in {
            "internship", "siwes / industrial training"
        }:
            continue
        if query:
            searchable = " ".join(
                [
                    item["title"],
                    item["organization"],
                    item["location"],
                    item["industry"],
                    item["description"],
                    *item["requirements"],
                    *item["preferred_skills"],
                ]
            ).lower()
            if query.lower() not in searchable:
                continue
        if location and location.lower() not in item["location"].lower() and not (
            item["is_remote"] and location.lower() in {"remote", "any", "online"}
        ):
            continue
        if industry and industry.lower() not in {"all disciplines", "all"} and industry.lower() not in item["industry"].lower():
            continue
        if category and category.lower() not in {"all categories", "all"} and category.lower() not in item["category"].lower():
            continue
        if source_type and source_type.lower() != item["source_type"].lower():
            continue
        if is_remote is not None and item["is_remote"] is not is_remote:
            continue
        by_id.setdefault(item["id"], item)
    return [Opportunity(**item) for item in by_id.values()]

@router.get("/{opp_id}", response_model=Opportunity)
def get_opportunity(opp_id: str, db: Session = Depends(get_db)):
    # Check local db first
    opp = repo.get_public_opportunity(db, opp_id)
    if opp:
        return _to_schema(opp)
    
    raise HTTPException(status_code=404, detail="Opportunity not found")

@router.put("/{opp_id}/save", response_model=Opportunity)
def toggle_save_opportunity(opp_id: str, db: Session = Depends(get_db)):
    opp = repo.get_public_opportunity(db, opp_id)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    opp.status = "saved" if opp.status != "saved" else "active"
    db.commit()
    return _to_schema(opp)
