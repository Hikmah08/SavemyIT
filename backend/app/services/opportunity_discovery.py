import asyncio
import hashlib
import html
import re
import calendar
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Awaitable, Callable
import logging
import httpx
import os
from app.services.brave_discovery import fetch_brave_verified_listings
from app.services.search_filters import (
    discipline_matches, is_student_listing, location_matches, query_matches,
)
from app.services.employer_sources import (
    _plain_text as _html_to_text,
    canonicalize_url,
    fetch_chevron_listings,
    fetch_evergreen_employer_pages,
)
from app.services.nigeria_discovery import (
    clear_nigeria_api_cache,
    fetch_jsearch_listings,
    fetch_nigeria_ats_listings,
    fetch_nigeria_rss_listings,
    fetch_remote_board_listings,
    fetch_serper_listings,
    fetch_tavily_listings,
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

ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
SOURCE_TIMEOUT = httpx.Timeout(8.0, connect=4.0)
# Live sources are re-read at most this often; the employer pages change daily at most,
# and re-scraping on every page view is slow and impolite to the source sites.
SOURCE_CACHE_SECONDS = int(os.getenv("OPPORTUNITY_SOURCE_CACHE_SECONDS", "900"))

_source_cache: dict[str, tuple[float, Any]] = {}
_source_locks: dict[tuple[int, str], asyncio.Lock] = {}


def clear_source_cache() -> None:
    _source_cache.clear()
    _source_locks.clear()
    clear_nigeria_api_cache()


async def _cached(name: str, loader: Callable[[], Awaitable[Any]]) -> Any:
    """Return a fresh cached value or load it once, even under concurrent requests."""
    entry = _source_cache.get(name)
    if entry and entry[0] > time.monotonic():
        return entry[1]
    loop_key = (id(asyncio.get_running_loop()), name)
    lock = _source_locks.setdefault(loop_key, asyncio.Lock())
    async with lock:
        entry = _source_cache.get(name)
        if entry and entry[0] > time.monotonic():
            return entry[1]
        value = await loader()
        if value is not None and SOURCE_CACHE_SECONDS > 0:
            _source_cache[name] = (time.monotonic() + SOURCE_CACHE_SECONDS, value)
        return value


async def _load_employer_records() -> list[dict[str, Any]]:
    """Read every employer adapter independently; one outage never hides the others."""
    records: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=SOURCE_TIMEOUT) as client:
        loaders = [
            ("chevron", lambda: fetch_chevron_listings(client, include_closed=True, limit=30)),
            ("evergreen", lambda: fetch_evergreen_employer_pages(client)),
        ]
        if os.getenv("BRAVE_SEARCH_API_KEY"):
            loaders.append(("brave", lambda: fetch_brave_verified_listings(client, include_closed=True, limit=20)))
        for name, load in loaders:
            try:
                records.extend(await load())
            except Exception as exc:  # adapters already degrade; this is a last guard per source
                logger.warning("Opportunity source %s unavailable: %s", name, type(exc).__name__)
    return records


async def _load_nigeria_free_sources() -> list[dict[str, Any]]:
    """Load zero-key Nigerian RSS boards, public ATS feeds, and remote internship APIs."""
    records: list[dict[str, Any]] = []
    async with httpx.AsyncClient(
        timeout=SOURCE_TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": "SavemyIT/1.1 (+https://savemyit.vercel.app)"},
    ) as client:
        batches = await asyncio.gather(
            fetch_nigeria_ats_listings(client),
            fetch_nigeria_rss_listings(client),
            fetch_remote_board_listings(client),
            return_exceptions=True,
        )
        for batch in batches:
            if isinstance(batch, list):
                records.extend(batch)
    return records


async def _load_nigeria_search_apis(query: str | None = None) -> list[dict[str, Any]]:
    """Load optional high-coverage web & social APIs (JSearch, Serper, Tavily) when keyed."""
    has_any = any(
        os.getenv(k)
        for k in ("JSEARCH_API_KEY", "RAPIDAPI_KEY", "SERPER_API_KEY", "TAVILY_API_KEY")
    )
    if not has_any:
        return []
    records: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=SOURCE_TIMEOUT, follow_redirects=True) as client:
        batches = await asyncio.gather(
            fetch_jsearch_listings(client, query=query),
            fetch_serper_listings(client, query=query),
            fetch_tavily_listings(client, query=query),
            return_exceptions=True,
        )
        for batch in batches:
            if isinstance(batch, list):
                records.extend(batch)
    return records


async def _load_arbeitnow_items() -> list[dict[str, Any]] | None:
    try:
        async with httpx.AsyncClient(timeout=SOURCE_TIMEOUT) as client:
            resp = await client.get(ARBEITNOW_URL)
        if resp.status_code != 200:
            logger.warning("Arbeitnow returned HTTP %s", resp.status_code)
            return None
        data = resp.json().get("data", [])
        return data if isinstance(data, list) else None
    except Exception as exc:
        logger.warning("Live Arbeitnow provider unavailable: %s", type(exc).__name__)
        return None

INTERNSHIP_WORDS = re.compile(
    r"(?<![a-z])(intern|interns|internship|internships|praktikum|praktikant|praktikantin|"
    r"werkstudent|werkstudentin|siwes|industrial training|industrial attachment|student placement)(?![a-z])"
)


def _plain_description(raw: Any) -> str:
    """Job-board descriptions arrive as HTML, sometimes HTML-escaped twice; show plain text."""
    text = str(raw or "")
    for _ in range(2):
        if "&lt;" in text or "&amp;" in text:
            text = html.unescape(text)
    return " ".join(_html_to_text(text).split())[:5000]


def _with_current_availability(record: dict[str, Any], today_iso: str) -> dict[str, Any]:
    """Re-derive "closed" from the source deadline so cached records never outlive it."""
    deadline = str(record.get("deadline") or "")
    metadata = record.get("discovery_metadata") or {}
    if (
        len(deadline) >= 10
        and deadline[:4].isdigit()
        and deadline[:10] < today_iso
        and metadata.get("availability_status") == "open"
    ):
        return {**record, "discovery_metadata": {**metadata, "availability_status": "closed"}}
    return record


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
            employer_records = await _cached("employer", _load_employer_records) or []
            nigeria_free = await _cached("nigeria_free", _load_nigeria_free_sources) or []
            nigeria_search = await _load_nigeria_search_apis(query=query) if include_unverified else []
            arbeitnow_items = await _cached("arbeitnow", _load_arbeitnow_items) if include_unverified else None
            candidate_records = [
                *employer_records,
                *(r for r in nigeria_free if include_unverified or r.get("verified")),
                *nigeria_search,
            ]
            today_iso = now_lagos.date().isoformat()
            for cached_record in candidate_records:
                employer_record = _with_current_availability(cached_record, today_iso)
                metadata = employer_record.get("discovery_metadata") or {}
                availability = metadata.get("availability_status", "unverified")
                if availability == "closed" and not include_closed:
                    continue
                if strict_recency and not employer_record.get("publication_date") and not availability.startswith("evergreen_"):
                    continue
                if (
                    strict_recency
                    and employer_record.get("publication_date")
                    and datetime.strptime(employer_record["publication_date"][:10], "%Y-%m-%d").replace(tzinfo=LAGOS_TZ)
                    < four_month_cutoff
                ):
                    continue
                searchable = " ".join(
                    str(employer_record.get(field) or "")
                    for field in ("title", "organization", "location", "industry", "description")
                ).lower()
                if not query_matches(searchable, q):
                    continue
                if undergraduate_only and not is_student_listing(employer_record.get("category")):
                    # Career portals and non-internship vacancies are not student placements.
                    continue
                if not location_matches(employer_record.get("location"), employer_record.get("is_remote", False), loc):
                    continue
                # SIWES schemes and general careers portals are open across disciplines;
                # discipline-specific programmes (e.g. engineering internships) are not.
                # Only programme/portal pages qualify, never a specific vacancy.
                discipline_neutral = availability.startswith("evergreen_") and str(
                    employer_record.get("category", "")
                ).lower() in {"siwes / industrial training", "career portal"}
                if not discipline_matches(searchable, ind, discipline_neutral=discipline_neutral):
                    continue
                if cat and cat not in {"all categories", "all"} and cat not in str(employer_record.get("category", "")).lower():
                    continue
                if src_type_filter and src_type_filter not in str(employer_record.get("source_type", "")).lower():
                    continue
                keys = dedup_keys(employer_record)
                if keys and not any(key in seen_keys for key in keys):
                    seen_keys.update(keys)
                    results.append(employer_record)

            if arbeitnow_items is not None:
                data = arbeitnow_items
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
                        description = _plain_description(item.get("description"))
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

                        # Whole words in the role's title/tags/type only: the letters "intern"
                        # also occur in "internal" and "international", and descriptions often
                        # mention internships generically.
                        role_text = " ".join([title, *map(str, tags), *map(str, job_types)]).lower()
                        internship_signal = bool(INTERNSHIP_WORDS.search(role_text))
                        if undergraduate_only:
                            if not internship_signal:
                                continue
                            if "graduate trainee" in role_text and not INTERNSHIP_WORDS.search(title.lower()):
                                continue

                        if strict_recency and (
                            not publication_date
                            or datetime.strptime(publication_date, "%Y-%m-%d").replace(tzinfo=LAGOS_TZ)
                            < four_month_cutoff
                        ):
                            continue
                        if not query_matches(f"{text} {organization} {item_location}", q):
                            continue
                        # Remote job-board posts do not state Nigeria eligibility, so "remote"
                        # only satisfies an explicit Remote filter, not a place filter.
                        if not location_matches(item_location, bool(item.get("remote", False)), loc):
                            continue
                        # Match the discipline on the title and tags; long job-board
                        # descriptions mention words like "law" in legal boilerplate.
                        if not discipline_matches(
                            f"{title} {' '.join(map(str, tags))}", ind, discipline_neutral=False
                        ):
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
                                "availability_status": "unverified",
                                "verification_status": "Retrieved from external API; not independently verified",
                                "source_id": f"arbeitnow:{slug}",
                                "original_post_url": url,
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
                    except (AttributeError, TypeError, ValueError) as item_err:
                        logger.debug("Skipping malformed Arbeitnow item: %s", type(item_err).__name__)
                        continue
                logger.info(f"Arbeitnow: {accepted} source listings accepted after filters")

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

        # Verified employer records always come first, followed by Nigerian-focused
        # boards/social/web discovery results, then global remote boards.
        verified = [r for r in results if r.get("verified")]
        unverified = [r for r in results if not r.get("verified")]
        nigeria_unverified = [
            r for r in unverified
            if "nigeria" in str(r.get("country") or "").lower()
            or "nigeria" in str(r.get("location") or "").lower()
        ]
        global_unverified = [r for r in unverified if r not in nigeria_unverified]
        results = verified + nigeria_unverified + global_unverified
        window = max(limit, len(verified))
        logger.info(f"Discovery complete: returning {min(len(results), window)} opportunities")
        return results[:window]
