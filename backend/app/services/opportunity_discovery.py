import hashlib
import json
import calendar
from datetime import datetime, timezone, timedelta
from typing import Any
import logging
import httpx
import os
from app.services.brave_discovery import fetch_brave_verified_listings
from app.services.employer_sources import (
    canonicalize_url,
    fetch_chevron_listings,
    fetch_evergreen_employer_pages,
)

logger = logging.getLogger("savemyit.opportunity_discovery")

# Default timezone: Africa/Lagos is UTC+1 (West Africa Time - WAT)
LAGOS_TZ = timezone(timedelta(hours=1), name="Africa/Lagos")

# Categories that are NOT undergraduate internships
NON_UNDERGRADUATE_CATEGORIES = {
    "graduate trainee", "scholarship", "fellowship", "postgraduate",
    "nysc-only", "nysc only", "experienced hire", "full-time graduate"
}

def get_current_lagos_time() -> datetime:
    return datetime.now(LAGOS_TZ)

def calculate_four_month_cutoff(ref_date: datetime) -> datetime:
    """Computes exact four-calendar-month cutoff from the given reference date."""
    year = ref_date.year
    month = ref_date.month - 4
    day = ref_date.day
    while month <= 0:
        month += 12
        year -= 1
    max_days = calendar.monthrange(year, month)[1]
    day = min(day, max_days)
    return datetime(year, month, day, 0, 0, 0, tzinfo=LAGOS_TZ)

# Opportunity records are retrieved from live employer and job-board sources only.
NIGERIA_AND_GLOBAL_FEEDS: list[dict[str, Any]] = []

class OpportunityDiscoveryService:
    @staticmethod
    async def search_opportunities(
        query: str | None = None,
        location: str | None = None,
        industry: str | None = None,
        category: str | None = None,
        undergraduate_only: bool = True,
        source_type: str | None = None,
        strict_recency: bool = True,
        sort_by: str = "newest",  # newest, closing_soon, relevance
        limit: int = 50,
        include_closed: bool = False,
        include_unverified: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Returns current source records without inventing employment details.
        When strict recency is enabled, records without a source publication date
        are excluded rather than being assigned a synthetic date.
        """
        now_lagos = get_current_lagos_time()
        four_month_cutoff = calculate_four_month_cutoff(now_lagos)

        q = (query or "").lower().strip()
        loc = (location or "").lower().strip()
        ind = (industry or "").lower().strip()
        cat = (category or "").lower().strip()
        src_type_filter = (source_type or "").lower().strip()

        results = []
        seen_keys: set[str] = set()

        def dedup_keys(opp: dict) -> tuple[str, ...]:
            metadata = opp.get("discovery_metadata") or {}
            source_id = str(metadata.get("source_id") or opp.get("id") or "").strip().lower()
            canonical_url = canonicalize_url(str(opp.get("url") or ""))
            title_key = " ".join(str(opp.get("title") or "").lower().split())
            organization_key = " ".join(str(opp.get("organization") or "").lower().split())
            keys = []
            if source_id:
                keys.append(f"source:{source_id}")
            if canonical_url:
                keys.append(f"url:{canonical_url}")
            if title_key and organization_key:
                keys.append(f"listing:{organization_key}|{title_key}")
            return tuple(keys)

        logger.info(
            f"Opportunity discovery: querying external source "
            f"[query={q!r}, location={loc!r}, industry={ind!r}, undergraduate_only={undergraduate_only}]"
        )

        if limit > 0:
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    employer_records = await fetch_chevron_listings(
                        client, include_closed=include_closed, limit=min(limit, 30)
                    )
                    employer_records.extend(await fetch_evergreen_employer_pages(client))
                    if os.getenv("BRAVE_SEARCH_API_KEY"):
                        employer_records.extend(await fetch_brave_verified_listings(
                            client, include_closed=include_closed, limit=min(limit, 20)
                        ))
                    for employer_record in employer_records:
                        metadata = employer_record.get("discovery_metadata") or {}
                        availability = metadata.get("availability_status", "unverified")
                        if availability == "closed" and not include_closed:
                            continue
                        if strict_recency and not employer_record.get("publication_date") and not availability.startswith("evergreen_"):
                            continue
                        searchable = " ".join(
                            str(employer_record.get(field) or "")
                            for field in ("title", "organization", "location", "industry", "description")
                        ).lower()
                        if q and q not in searchable:
                            continue
                        if loc and loc not in str(employer_record.get("location", "")).lower():
                            continue
                        if ind and ind not in {"all disciplines", "all"} and ind not in searchable:
                            continue
                        if cat and cat not in {"all categories", "all"} and cat not in str(employer_record.get("category", "")).lower():
                            continue
                        if src_type_filter and src_type_filter not in str(employer_record.get("source_type", "")).lower():
                            continue
                        keys = dedup_keys(employer_record)
                        if keys and not any(key in seen_keys for key in keys):
                            seen_keys.update(keys)
                            results.append(employer_record)

                    resp = await client.get("https://www.arbeitnow.com/api/job-board-api") if include_unverified else None
                    if resp is not None and resp.status_code == 200:
                        data = resp.json().get("data", [])
                        logger.info(f"Arbeitnow live feed: {len(data)} raw listings retrieved")
                        accepted = 0
                        for item in data:
                            try:
                                # External-board listings remain optional because
                                # eligibility and employer availability are not
                                # independently verified by the provider response.
                                if not include_unverified:
                                    continue
                                title = str(item.get("title") or "").strip()
                                organization = str(item.get("company_name") or "").strip()
                                description = str(item.get("description") or "")
                                tags = item.get("tags") or []
                                item_location = str(item.get("location") or "").strip()
                                url = str(item.get("url") or "").strip()
                                text = f"{title} {description} {' '.join(map(str, tags))}".lower()
                                job_types = item.get("job_types") or []
                                publication_date = None
                                created_at = item.get("created_at")
                                if created_at is not None:
                                    try:
                                        published = datetime.fromtimestamp(
                                            float(created_at), timezone.utc
                                        ).astimezone(LAGOS_TZ)
                                        publication_date = published.strftime("%Y-%m-%d")
                                    except (OverflowError, OSError, TypeError, ValueError):
                                        logger.debug("Ignoring invalid source publication timestamp")

                                slug = str(item.get("slug") or "").strip()
                                if (
                                    not title
                                    or not organization
                                    or not slug
                                    or not url.startswith(("https://", "http://"))
                                ):
                                    continue

                                internship_signal = any(
                                    phrase in text
                                    for phrase in ("intern", "siwes", "industrial training", "placement")
                                )
                                if undergraduate_only:
                                    if not internship_signal:
                                        continue
                                    if "graduate trainee" in text and "intern" not in text:
                                        continue

                                if strict_recency and (
                                    not publication_date
                                    or datetime.strptime(publication_date, "%Y-%m-%d").replace(tzinfo=LAGOS_TZ)
                                    < four_month_cutoff
                                ):
                                    continue
                                if q and q not in text:
                                    continue
                                if loc and loc not in item_location.lower() and not item.get("remote", False):
                                    continue
                                if ind and ind not in ("all disciplines", "all") and ind not in text:
                                    continue

                                category_name = (
                                    "SIWES / Industrial Training"
                                    if "siwes" in text or "industrial training" in text
                                    else "Internship" if internship_signal
                                    else "Opportunity"
                                )
                                ext_opp = {
                                    "id": f"arb_{slug}" if len(slug) <= 32 else f"arb_{slug[:20]}_{hashlib.sha256(slug.encode('utf-8')).hexdigest()[:10]}",
                                    "title": title,
                                    "organization": organization,
                                    "department": None,
                                    "location": item_location or ("Remote" if item.get("remote") else "Not specified by source"),
                                    "country": "Not specified by source",
                                    "is_remote": item.get("remote", False),
                                    "industry": "Not specified by source",
                                    "category": category_name,
                                    "employment_type": ", ".join(map(str, job_types)) or (
                                        "Internship" if internship_signal else "Not specified by source"
                                    ),
                                    "eligible_levels": [],
                                    "duration": None,
                                    "compensation": None,
                                    "publication_date": publication_date,
                                    "deadline": "Not provided by source",
                                    "url": url,
                                    "description": description[:5000],
                                    "requirements": [],
                                    "preferred_skills": [],
                                    "source": "Arbeitnow",
                                    "source_type": "External job board",
                                    "verified": False,
                                    "is_recent": bool(
                                        publication_date
                                        and datetime.strptime(publication_date, "%Y-%m-%d").replace(tzinfo=LAGOS_TZ)
                                        >= four_month_cutoff
                                    ),
                                    "recency_status": (
                                        "Publication date within four months"
                                        if publication_date
                                        else "Publication date not provided by source"
                                    ),
                                    "discovery_metadata": {
                                        "verification_status": "Retrieved from external API; not independently verified"
                                    }
                                }
                                if (
                                    cat
                                    and cat not in ("all categories", "all")
                                    and cat not in ext_opp["category"].lower()
                                    and cat not in text
                                ):
                                    continue
                                if src_type_filter and src_type_filter not in ext_opp["source_type"].lower():
                                    continue
                                keys = dedup_keys(ext_opp)
                                if keys and not any(key in seen_keys for key in keys):
                                    seen_keys.update(keys)
                                    results.append(ext_opp)
                                    accepted += 1
                                if len(results) >= limit:
                                    break
                            except Exception as item_err:
                                logger.debug(f"Arbeitnow item error: {item_err}")
                                continue
                        logger.info(f"Arbeitnow: {accepted} source listings accepted after filters")
            except Exception as e:
                logger.warning("Live Arbeitnow provider unavailable: %s", e)

        # Sorting
        if sort_by == "closing_soon":
            results.sort(key=lambda x: (
                x.get("deadline") == "Not provided by source",
                x.get("deadline", "9999-99-99")
            ))
        elif sort_by == "relevance" and q:
            # Score by number of query words matching title
            def relevance_score(opp: dict) -> int:
                return sum(1 for w in q.split() if w in opp.get("title", "").lower())
            results.sort(key=relevance_score, reverse=True)
        else:  # default: newest first
            results.sort(key=lambda x: x.get("publication_date") or "1970-01-01", reverse=True)

        logger.info(f"Discovery complete: returning {min(len(results), limit)} opportunities")
        return results[:limit]
