"""Single mapping from stored opportunity rows to the public API schema."""
import json

from app.models.db_models import DBOpportunity
from app.models.schemas import Opportunity


def _json_list(raw: str | None) -> list:
    try:
        value = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def opportunity_to_schema(opp: DBOpportunity, *, saved: bool = False) -> Opportunity:
    # Availability cannot be asserted for rows loaded from the database alone; live
    # discovery metadata is returned directly from the source adapters instead.
    return Opportunity(
        id=opp.id,
        title=opp.title,
        organization=opp.organization,
        department=opp.department,
        location=opp.location,
        country=opp.country or "Not specified by source",
        is_remote=bool(opp.is_remote),
        industry=opp.industry,
        category=opp.category or "Opportunity",
        employment_type=opp.employment_type or "Not specified by source",
        duration=opp.duration,
        compensation=opp.compensation,
        publication_date=opp.publication_date,
        deadline=opp.deadline or "Not provided by source",
        url=opp.url,
        description=opp.description,
        requirements=_json_list(opp.requirements_data),
        preferred_skills=_json_list(opp.preferred_skills_data),
        eligible_levels=_json_list(opp.eligible_levels_data),
        source=opp.source,
        source_type=opp.source_type or "External job board",
        discovery_metadata={
            "availability_status": "unverified",
            "verification_status": "stored_record_not_rechecked",
            "source_id": opp.id,
            "original_post_url": opp.url,
        },
        verified=bool(opp.verified),
        status="saved" if saved else "active",
        created_at=opp.created_at,
    )
