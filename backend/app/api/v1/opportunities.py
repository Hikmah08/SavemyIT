import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from app.core.auth import get_current_user, get_optional_user
from app.models.db_models import get_db, DBUser
from app.models.schemas import Opportunity
from app.repositories.database import repo
from app.services.opportunity_mapping import opportunity_to_schema
from app.services.search_filters import discipline_matches, location_matches, query_matches
from app.services.opportunity_discovery import (
    OpportunityDiscoveryService,
    calculate_four_month_cutoff,
    get_current_lagos_time,
)

router = APIRouter()

_to_schema = opportunity_to_schema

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
    include_closed: bool = Query(False, description="Include listings whose source deadline has passed"),
    include_unverified: bool = Query(False, description="Include external listings not independently verified at the employer source"),
    db: Session = Depends(get_db),
    current_user: Optional[DBUser] = Depends(get_optional_user),
):
    # Sanitize and extract values if defaults are FastAPI Query objects
    def _val(v, default=None):
        if v is None or hasattr(v, "default"):
            return default
        return v

    q_val = _val(query, None)
    query_str = str(q_val).strip() if q_val is not None else None
    status_val = _val(status, None)
    loc_val = _val(location, None)
    ind_val = _val(industry, None)
    cat_val = _val(category, None)
    src_type_val = _val(source_type, None)
    is_remote_val = _val(is_remote, None)
    undergrad_val = True if hasattr(undergraduate_only, "default") else bool(undergraduate_only)
    recency_val = True if hasattr(strict_recency, "default") else bool(strict_recency)
    sort_by_val = "newest" if hasattr(sort_by, "default") else str(sort_by)
    include_live_val = True if hasattr(include_live, "default") else bool(include_live)
    include_closed_val = False if hasattr(include_closed, "default") else bool(include_closed)
    include_unverified_val = False if hasattr(include_unverified, "default") else bool(include_unverified)
    discovered_opps = []
    if include_live_val:
        try:
            discovered_opps = await OpportunityDiscoveryService.search_opportunities(
                query=query_str,
                location=loc_val,
                industry=ind_val,
                category=cat_val,
                source_type=src_type_val,
                strict_recency=recency_val,
                sort_by=sort_by_val,
                undergraduate_only=undergrad_val,
                include_closed=include_closed_val,
                include_unverified=include_unverified_val,
                limit=50
            )
        except Exception as exc:
            # Discovery must never take down the finder; stored saved items still render.
            logging.getLogger(__name__).warning("Error retrieving live opportunities: %s", type(exc).__name__)
            discovered_opps = []

    # 2. Apply source_type filter if requested
    if src_type_val:
        discovered_opps = [
            o for o in discovered_opps
            if o.get("source_type", "").lower() == src_type_val.lower()
        ]
    if is_remote_val is not None:
        discovered_opps = [o for o in discovered_opps if o.get("is_remote", False) is is_remote_val]

    repo.upsert_discovered_opportunities(db, discovered_opps)
    saved_ids = repo.get_saved_opportunity_ids(db, current_user.id) if current_user else set()
    by_id = {
        item["id"]: {**item, "status": "saved" if item["id"] in saved_ids else "active"}
        for item in discovered_opps
    }
    if status_val:
        by_id = {k: v for k, v in by_id.items() if v["status"].lower() == status_val.lower()}
    cutoff = calculate_four_month_cutoff(get_current_lagos_time()).strftime("%Y-%m-%d")
    for stored in repo.get_opportunities(db):
        is_saved = stored.id in saved_ids
        item = _to_schema(stored, saved=is_saved).model_dump(mode="json")
        if status_val and item["status"].lower() != status_val.lower():
            continue
        if not is_saved and item["id"] not in by_id:
            continue
        if not is_saved and recency_val and (not item["publication_date"] or item["publication_date"] < cutoff):
            continue
        if not is_saved and undergrad_val and item["category"].lower() not in {
            "internship", "siwes / industrial training"
        }:
            continue
        if query_str:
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
            if not query_matches(searchable, query_str):
                continue
        if not location_matches(item["location"], item["is_remote"], loc_val):
            continue
        if not discipline_matches(
            " ".join([item["title"], item["industry"], item["description"]]), ind_val,
            discipline_neutral=item["category"].lower() == "career portal",
        ):
            continue
        if cat_val and cat_val.lower() not in {"all categories", "all"} and cat_val.lower() not in item["category"].lower():
            continue
        if src_type_val and src_type_val.lower() != item["source_type"].lower():
            continue
        if is_remote_val is not None and item["is_remote"] is not is_remote_val:
            continue
        by_id.setdefault(item["id"], item)
    return [Opportunity(**item) for item in by_id.values()]

@router.get("/{opp_id}", response_model=Opportunity)
def get_opportunity(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[DBUser] = Depends(get_optional_user),
):
    opp = repo.get_public_opportunity(db, opp_id)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    saved = bool(current_user) and opp.id in repo.get_saved_opportunity_ids(db, current_user.id)
    return _to_schema(opp, saved=saved)

@router.put("/{opp_id}/save", response_model=Opportunity)
def toggle_save_opportunity(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    """Toggle the signed-in user's bookmark. Saved state is per user, never global."""
    opp = repo.get_public_opportunity(db, opp_id)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    saved = repo.toggle_saved_opportunity(db, current_user.id, opp.id)
    return _to_schema(opp, saved=saved)
