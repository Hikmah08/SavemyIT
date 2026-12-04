"""Multi-source Nigerian & social/web opportunity discovery adapters.

Combines:
1. Zero-key Nigerian job-board RSS feeds (MyJobMag, HotNigerianJobs, Opportunities For
   Africans, OpportunityDesk).
2. Zero-key official employer ATS JSON feeds (Moniepoint Greenhouse) & remote boards
   (Jobicy, Remotive).
3. Optional high-coverage web & social discovery APIs (JSearch via RapidAPI for Google
   for Jobs/LinkedIn/Indeed in Nigeria; Serper.dev for Google Search across LinkedIn,
   X/Twitter, and Nigerian company sites; Tavily AI Search for open-web & social).

Every record preserves its exact source URL and provenance. External boards and
public social/web search results are labeled ``unverified`` unless fetched directly
from an official employer ATS.
"""
from __future__ import annotations

import asyncio
import email.utils
import hashlib
import html
import logging
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.services.employer_sources import _plain_text, canonicalize_url

logger = logging.getLogger("savemyit.nigeria_discovery")

LAGOS_TZ = timezone(timedelta(hours=1), name="Africa/Lagos")

# Whole-word internship/SIWES signals. Checked on title/tags so "internal" or
# "international" never masquerades as an internship.
INTERN_TITLE_RE = re.compile(
    r"(?<![a-z])(intern|interns|internship|internships|siwes|industrial training|"
    r"industrial attachment|student placement|summer intern|graduate intern|"
    r"undergraduate intern|it placement|it student|nysc intern)(?![a-z])",
    re.IGNORECASE,
)

# Broader early-career signal for undergraduate_only=False (graduate trainee / fellowship).
EARLY_CAREER_RE = re.compile(
    r"(?<![a-z])(intern|interns|internship|internships|siwes|industrial training|"
    r"graduate trainee|graduate program|graduate programme|fellowship|apprentice|"
    r"apprenticeship|trainee|entry[- ]level|scholarship)(?![a-z])",
    re.IGNORECASE,
)

NIGERIA_PLACE_HINTS: tuple[tuple[str, str], ...] = (
    ("lagos", "Lagos, Nigeria"),
    ("ikeja", "Lagos, Nigeria"),
    ("lekki", "Lagos, Nigeria"),
    ("victoria island", "Lagos, Nigeria"),
    ("yaba", "Lagos, Nigeria"),
    ("abuja", "Abuja (FCT), Nigeria"),
    ("fct", "Abuja (FCT), Nigeria"),
    ("port harcourt", "Port Harcourt, Rivers, Nigeria"),
    ("rivers", "Rivers State, Nigeria"),
    ("ibadan", "Ibadan, Oyo, Nigeria"),
    ("oyo", "Oyo State, Nigeria"),
    ("abeokuta", "Abeokuta, Ogun, Nigeria"),
    ("ogun", "Ogun State, Nigeria"),
    ("kano", "Kano, Nigeria"),
    ("enugu", "Enugu, Nigeria"),
    ("kaduna", "Kaduna, Nigeria"),
    ("benin", "Benin City, Edo, Nigeria"),
    ("warri", "Warri, Delta, Nigeria"),
    ("delta", "Delta State, Nigeria"),
    ("anambra", "Anambra State, Nigeria"),
    ("uyo", "Uyo, Akwa Ibom, Nigeria"),
    ("ilorin", "Ilorin, Kwara, Nigeria"),
    ("owerri", "Owerri, Imo, Nigeria"),
    ("calabar", "Calabar, Cross River, Nigeria"),
)

RSS_FEEDS: tuple[dict[str, str], ...] = (
    {
        "id_prefix": "mjm",
        "url": "https://www.myjobmag.com/jobsxml.xml",
        "source": "MyJobMag",
        "source_type": "Nigerian Job Board",
        "nigeria_native": "1",
    },
    {
        "id_prefix": "hnj",
        "url": "https://www.hotnigerianjobs.com/feed/rss.xml",
        "source": "HotNigerianJobs",
        "source_type": "Nigerian Job Board",
        "nigeria_native": "1",
    },
    {
        "id_prefix": "ofa",
        "url": "https://www.opportunitiesforafricans.com/feed/",
        "source": "Opportunities For Africans",
        "source_type": "Opportunity Aggregator",
        "nigeria_native": "0",
    },
    {
        "id_prefix": "od",
        "url": "https://opportunitydesk.org/feed/",
        "source": "OpportunityDesk",
        "source_type": "Opportunity Aggregator",
        "nigeria_native": "0",
    },
)

JSEARCH_URL = "https://jsearch.p.rapidapi.com/search"
SERPER_URL = "https://google.serper.dev/search"
TAVILY_URL = "https://api.tavily.com/search"

_api_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}


def clear_nigeria_api_cache() -> None:
    _api_cache.clear()


def _clean_text(raw: Any, limit: int = 4000) -> str:
    text = str(raw or "")
    for _ in range(2):
        if "&lt;" in text or "&amp;" in text or "&#" in text:
            text = html.unescape(text)
    return " ".join(_plain_text(text).split())[:limit]


def _parse_rfc_or_iso_date(raw: str | None) -> str | None:
    if not raw:
        return None
    val = raw.strip()
    if len(val) >= 10 and val[:4].isdigit() and val[4:5] == "-":
        try:
            return date.fromisoformat(val[:10]).isoformat()
        except ValueError:
            pass
    try:
        dt = email.utils.parsedate_to_datetime(val)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(LAGOS_TZ).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def _split_title_and_org(title: str, default_org: str) -> tuple[str, str]:
    """Parse 'Role Title at Company Name' headlines common on Nigerian job boards."""
    if " at " in title:
        role, org = title.rsplit(" at ", 1)
        role_c, org_c = role.strip(" -–|"), org.strip(" -–|")
        if role_c and org_c and len(org_c) <= 90:
            return role_c, org_c
    return title.strip(), default_org


def _infer_nigeria_location(text: str, *, default_nigeria: bool = True) -> tuple[str, str, bool]:
    lower = text.lower()
    is_remote = bool(re.search(r"\bremote\b", lower))
    for needle, label in NIGERIA_PLACE_HINTS:
        if re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", lower):
            return (f"{label} (Remote)" if is_remote else label), "Nigeria", is_remote
    if "nigeria" in lower or default_nigeria:
        return ("Remote (Nigeria)" if is_remote else "Nigeria"), "Nigeria", is_remote
    if is_remote and any(term in lower for term in ("africa", "global", "worldwide", "anywhere")):
        return "Remote (Africa / Global)", "Not specified by source", True
    return "Not specified by source", "Not specified by source", is_remote


def _classify_category(title: str, description: str = "") -> str:
    combined = f"{title} {description}".lower()
    if "siwes" in combined or "industrial training" in combined or "industrial attachment" in combined:
        return "SIWES / Industrial Training"
    if INTERN_TITLE_RE.search(title):
        return "Internship"
    if "graduate trainee" in combined or "graduate program" in combined:
        return "Graduate Trainee"
    if "fellowship" in combined:
        return "Fellowship"
    if "scholarship" in combined:
        return "Scholarship"
    return "Opportunity"


def _make_record(
    *,
    record_id: str,
    title: str,
    organization: str,
    location: str,
    country: str,
    is_remote: bool,
    category: str,
    employment_type: str,
    publication_date: str | None,
    deadline: str,
    url: str,
    description: str,
    source: str,
    source_type: str,
    verified: bool,
    availability_status: str,
    discovery_extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    today_iso = datetime.now(LAGOS_TZ).date().isoformat()
    metadata = {
        "availability_status": availability_status,
        "verification_status": (
            "official_employer_ats" if verified else "discovered_external_or_social_source"
        ),
        "source_id": record_id,
        "original_post_url": url,
        "last_verified": today_iso,
        **(discovery_extra or {}),
    }
    return {
        "id": record_id,
        "title": title[:220],
        "organization": organization[:150] or "Not specified by source",
        "department": None,
        "location": location,
        "country": country,
        "is_remote": is_remote,
        "industry": "Not specified by source",
        "category": category,
        "employment_type": employment_type,
        "eligible_levels": ["Undergraduate"] if category == "SIWES / Industrial Training" else [],
        "duration": None,
        "compensation": None,
        "publication_date": publication_date,
        "deadline": deadline or "Not provided by source",
        "url": url,
        "description": description[:5000],
        "requirements": [],
        "preferred_skills": [],
        "source": source,
        "source_type": source_type,
        "verified": verified,
        "discovery_metadata": metadata,
    }


def parse_rss_items(xml_text: str, feed: dict[str, str]) -> list[dict[str, Any]]:
    """Parse an RSS 2.0 or Atom XML feed into normalized opportunity records."""
    if not xml_text or "<" not in xml_text:
        return []
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        return []

    records: list[dict[str, Any]] = []
    nigeria_native = feed.get("nigeria_native") == "1"
    for item in root.findall(".//item"):
        raw_title = _clean_text(item.findtext("title"), 240)
        link = canonicalize_url(_clean_text(item.findtext("link"), 600))
        if not raw_title or not link.startswith(("https://", "http://")):
            continue
        desc_el = item.find("{http://purl.org/rss/1.0/modules/content/}encoded")
        raw_desc = desc_el.text if desc_el is not None and desc_el.text else item.findtext("description")
        description = _clean_text(raw_desc, 3500)
        categories = " ".join(_clean_text(c.text, 80) for c in item.findall("category") if c.text)

        # Must carry an internship/early-career signal in the title or RSS categories
        # so general full-time jobs containing "internal" are never included.
        signal_text = f"{raw_title} {categories}"
        if not EARLY_CAREER_RE.search(signal_text):
            continue

        # Global African aggregators must mention Nigeria, Africa, or worldwide/remote eligibility.
        combined = f"{raw_title} {description} {categories}".lower()
        if not nigeria_native and not any(
            term in combined for term in ("nigeria", "nigerian", "african", "africa", "lagos", "abuja", "worldwide", "global")
        ):
            continue

        clean_title, org = _split_title_and_org(raw_title, feed["source"])
        category = _classify_category(clean_title, description)
        location, country, is_remote = _infer_nigeria_location(
            f"{raw_title} {description}", default_nigeria=nigeria_native
        )
        pub_date = _parse_rfc_or_iso_date(item.findtext("pubDate"))
        slug_hash = hashlib.sha256(link.encode("utf-8")).hexdigest()[:12]
        records.append(
            _make_record(
                record_id=f"{feed['id_prefix']}_{slug_hash}",
                title=clean_title,
                organization=org,
                location=location,
                country=country,
                is_remote=is_remote,
                category=category,
                employment_type=category if category != "Opportunity" else "Not specified by source",
                publication_date=pub_date,
                deadline="Not provided by source",
                url=link,
                description=description or raw_title,
                source=feed["source"],
                source_type=feed["source_type"],
                verified=False,
                availability_status="unverified",
            )
        )
    return records


async def fetch_nigeria_rss_listings(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    """Fetch and normalize all Nigerian job-board and African opportunity RSS feeds."""
    async def load(feed: dict[str, str]) -> list[dict[str, Any]]:
        try:
            resp = await client.get(feed["url"])
            resp.raise_for_status()
            return parse_rss_items(resp.text, feed)
        except Exception as exc:
            logger.info("RSS feed %s unavailable: %s", feed["source"], type(exc).__name__)
            return []

    batches = await asyncio.gather(*(load(feed) for feed in RSS_FEEDS))
    return [record for batch in batches for record in batch]


async def fetch_nigeria_ats_listings(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    """Read official Nigerian employer public ATS JSON feeds (currently Moniepoint Greenhouse)."""
    url = "https://boards-api.greenhouse.io/v1/boards/moniepoint/jobs?content=true"
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        jobs = resp.json().get("jobs") or []
    except Exception as exc:
        logger.info("Moniepoint Greenhouse ATS unavailable: %s", type(exc).__name__)
        return []

    records: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        title = str(job.get("title") or "").strip()
        job_url = canonicalize_url(str(job.get("absolute_url") or ""))
        if not title or not job_url.startswith("https://"):
            continue
        loc_name = str((job.get("location") or {}).get("name") or "")
        desc = _clean_text(job.get("content"), 4000)
        if not ("nigeria" in loc_name.lower() or "nigeria" in desc.lower()):
            continue
        if not EARLY_CAREER_RE.search(title):
            continue
        category = _classify_category(title, desc)
        pub_date = _parse_rfc_or_iso_date(job.get("updated_at"))
        job_id = str(job.get("id") or hashlib.sha256(job_url.encode("utf-8")).hexdigest()[:10])
        records.append(
            _make_record(
                record_id=f"moniepoint_{job_id}",
                title=title,
                organization="Moniepoint",
                location=loc_name or "Nigeria",
                country="Nigeria",
                is_remote="remote" in loc_name.lower(),
                category=category,
                employment_type=category if category != "Opportunity" else "Full-Time / Trainee",
                publication_date=pub_date,
                deadline="Not provided by source",
                url=job_url,
                description=desc or title,
                source="Moniepoint Official Careers",
                source_type="Official Employer",
                verified=True,
                availability_status="open",
            )
        )
    return records


async def fetch_remote_board_listings(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    """Fetch Nigeria-eligible remote internships from Jobicy and Remotive public APIs."""
    records: list[dict[str, Any]] = []

    async def load_jobicy() -> list[dict[str, Any]]:
        try:
            resp = await client.get("https://jobicy.com/api/v2/remote-jobs?count=30")
            resp.raise_for_status()
            jobs = resp.json().get("jobs") or []
        except Exception as exc:
            logger.info("Jobicy API unavailable: %s", type(exc).__name__)
            return []
        out: list[dict[str, Any]] = []
        for job in jobs:
            if not isinstance(job, dict):
                continue
            title = _clean_text(job.get("jobTitle"), 200)
            url = canonicalize_url(str(job.get("url") or ""))
            geo = str(job.get("jobGeo") or "")
            job_type = str(job.get("jobType") or "")
            if not title or not url.startswith("https://"):
                continue
            if not INTERN_TITLE_RE.search(f"{title} {job_type}"):
                continue
            if not any(term in geo.lower() for term in ("anywhere", "worldwide", "africa", "nigeria", "emea")):
                continue
            out.append(
                _make_record(
                    record_id=f"jobicy_{job.get('id') or hashlib.sha256(url.encode()).hexdigest()[:10]}",
                    title=title,
                    organization=_clean_text(job.get("companyName"), 120) or "Remote Employer",
                    location=f"Remote ({geo})" if geo else "Remote",
                    country="Nigeria" if "nigeria" in geo.lower() else "Not specified by source",
                    is_remote=True,
                    category="Internship",
                    employment_type=job_type or "Remote Internship",
                    publication_date=_parse_rfc_or_iso_date(job.get("pubDate")),
                    deadline="Not provided by source",
                    url=url,
                    description=_clean_text(job.get("jobDescription") or job.get("jobExcerpt"), 3500),
                    source="Jobicy",
                    source_type="External job board",
                    verified=False,
                    availability_status="unverified",
                )
            )
        return out

    async def load_remotive() -> list[dict[str, Any]]:
        try:
            resp = await client.get("https://remotive.com/api/remote-jobs?search=intern")
            resp.raise_for_status()
            jobs = resp.json().get("jobs") or []
        except Exception as exc:
            logger.info("Remotive API unavailable: %s", type(exc).__name__)
            return []
        out: list[dict[str, Any]] = []
        for job in jobs[:40]:
            if not isinstance(job, dict):
                continue
            title = _clean_text(job.get("title"), 200)
            url = canonicalize_url(str(job.get("url") or ""))
            geo = str(job.get("candidate_required_location") or "")
            if not title or not url.startswith("https://") or not INTERN_TITLE_RE.search(title):
                continue
            if geo and not any(term in geo.lower() for term in ("anywhere", "worldwide", "africa", "nigeria", "emea", "global")):
                continue
            out.append(
                _make_record(
                    record_id=f"remotive_{job.get('id') or hashlib.sha256(url.encode()).hexdigest()[:10]}",
                    title=title,
                    organization=_clean_text(job.get("company_name"), 120) or "Remote Employer",
                    location=f"Remote ({geo})" if geo else "Remote (Worldwide)",
                    country="Nigeria" if "nigeria" in geo.lower() else "Not specified by source",
                    is_remote=True,
                    category="Internship",
                    employment_type="Remote Internship",
                    publication_date=_parse_rfc_or_iso_date(job.get("publication_date")),
                    deadline="Not provided by source",
                    url=url,
                    description=_clean_text(job.get("description"), 3500),
                    source="Remotive",
                    source_type="External job board",
                    verified=False,
                    availability_status="unverified",
                )
            )
        return out

    res_a, res_b = await asyncio.gather(load_jobicy(), load_remotive())
    records.extend(res_a)
    records.extend(res_b)
    return records


def _cached_api_get(name: str) -> list[dict[str, Any]] | None:
    entry = _api_cache.get(name)
    if entry and entry[0] > time.monotonic():
        return entry[1]
    return None


def _cached_api_set(name: str, items: list[dict[str, Any]], ttl_seconds: int) -> None:
    if ttl_seconds > 0:
        _api_cache[name] = (time.monotonic() + ttl_seconds, items)


async def fetch_jsearch_listings(
    client: httpx.AsyncClient,
    *,
    api_key: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    """Query JSearch (Google for Jobs / LinkedIn / Indeed / Glassdoor in Nigeria)."""
    key = api_key or os.getenv("JSEARCH_API_KEY") or os.getenv("RAPIDAPI_KEY")
    if not key:
        return []
    q_text = f"{query.strip()} internship Nigeria" if query and query.strip() else "undergraduate internship OR SIWES Nigeria"
    cache_key = f"jsearch:{q_text.lower()}"
    cached = _cached_api_get(cache_key)
    if cached is not None:
        return cached
    try:
        resp = await client.get(
            JSEARCH_URL,
            headers={
                "X-RapidAPI-Key": key,
                "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
            },
            params={"query": q_text, "page": "1", "num_pages": "1", "country": "ng", "date_posted": "month"},
        )
        resp.raise_for_status()
        items = resp.json().get("data") or []
    except Exception as exc:
        logger.info("JSearch API unavailable: %s", type(exc).__name__)
        return []

    records: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = _clean_text(item.get("job_title"), 200)
        apply_url = canonicalize_url(str(item.get("job_apply_link") or item.get("job_google_link") or ""))
        if not title or not apply_url.startswith(("https://", "http://")):
            continue
        if not EARLY_CAREER_RE.search(f"{title} {item.get('job_employment_type', '')}"):
            continue
        city = item.get("job_city") or ""
        state = item.get("job_state") or ""
        country = item.get("job_country") or "Nigeria"
        loc = ", ".join(p for p in (city, state, "Nigeria" if country.upper() == "NG" else country) if p) or "Nigeria"
        publisher = str(item.get("job_publisher") or "Google Jobs").strip()
        desc = _clean_text(item.get("job_description"), 4000)
        category = _classify_category(title, desc)
        jid = str(item.get("job_id") or hashlib.sha256(apply_url.encode()).hexdigest()[:12])
        jid_clean = re.sub(r"[^a-zA-Z0-9_-]", "", jid)[:24] or hashlib.sha256(apply_url.encode()).hexdigest()[:12]
        records.append(
            _make_record(
                record_id=f"jsearch_{jid_clean}",
                title=title,
                organization=_clean_text(item.get("employer_name"), 120) or publisher,
                location=loc,
                country="Nigeria",
                is_remote=bool(item.get("job_is_remote")),
                category=category,
                employment_type=str(item.get("job_employment_type") or category),
                publication_date=_parse_rfc_or_iso_date(item.get("job_posted_at_datetime_utc")),
                deadline=_parse_rfc_or_iso_date(item.get("job_offer_expiration_datetime_utc")) or "Not provided by source",
                url=apply_url,
                description=desc or title,
                source="JSearch (Google Jobs)",
                source_type="Social & Web Search API",
                verified=False,
                availability_status="unverified",
                discovery_extra={"publisher": publisher},
            )
        )
    _cached_api_set(cache_key, records, int(os.getenv("SEARCH_API_CACHE_SECONDS", "21600")))
    return records


def _classify_web_social_source(url: str, prefix: str) -> tuple[str, str]:
    host = (urlsplit(url).hostname or "").lower()
    if "linkedin.com" in host:
        return f"{prefix} (LinkedIn)", "Social & Web Search API"
    if host in {"x.com", "www.x.com", "twitter.com", "www.twitter.com"} or host.endswith(".x.com"):
        return f"{prefix} (X / Twitter)", "Social & Web Search API"
    return f"{prefix} (Social & Web)", "Social & Web Search API"


async def fetch_serper_listings(
    client: httpx.AsyncClient,
    *,
    api_key: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    """Scan Google Search via Serper.dev across X/Twitter, LinkedIn, and Nigerian boards."""
    key = api_key or os.getenv("SERPER_API_KEY")
    if not key:
        return []
    user_q = (query or "").strip()
    cache_key = f"serper:{user_q.lower()}"
    cached = _cached_api_get(cache_key)
    if cached is not None:
        return cached

    queries = [
        f'{user_q} (internship OR SIWES OR "industrial training") Nigeria (site:ng.linkedin.com/jobs OR site:myjobmag.com OR site:jobberman.com OR site:interns.ng)'.strip(),
        f'{user_q} (internship OR SIWES OR "industrial training") (Nigeria OR Lagos OR Abuja) (site:x.com OR site:twitter.com)'.strip(),
    ]

    async def run_query(q: str) -> list[dict[str, Any]]:
        try:
            resp = await client.post(
                SERPER_URL,
                headers={"X-API-KEY": key, "Content-Type": "application/json"},
                json={"q": q, "gl": "ng", "hl": "en", "num": 15, "tbs": "qdr:m"},
            )
            resp.raise_for_status()
            return resp.json().get("organic") or []
        except Exception as exc:
            logger.info("Serper API unavailable: %s", type(exc).__name__)
            return []

    batches = await asyncio.gather(*(run_query(q) for q in queries))
    records: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for items in batches:
        for item in items:
            if not isinstance(item, dict):
                continue
            raw_title = _clean_text(item.get("title"), 220)
            link = canonicalize_url(str(item.get("link") or ""))
            snippet = _clean_text(item.get("snippet"), 2000)
            if not raw_title or not link.startswith(("https://", "http://")) or link in seen_urls:
                continue
            if not EARLY_CAREER_RE.search(f"{raw_title} {snippet}"):
                continue
            seen_urls.add(link)
            source_label, source_type = _classify_web_social_source(link, "Serper")
            clean_title, org = _split_title_and_org(raw_title, source_label)
            category = _classify_category(clean_title, snippet)
            location, country, is_remote = _infer_nigeria_location(f"{raw_title} {snippet}", default_nigeria=True)
            records.append(
                _make_record(
                    record_id=f"serper_{hashlib.sha256(link.encode()).hexdigest()[:12]}",
                    title=clean_title,
                    organization=org,
                    location=location,
                    country=country,
                    is_remote=is_remote,
                    category=category,
                    employment_type=category if category != "Opportunity" else "Not specified by source",
                    publication_date=_parse_rfc_or_iso_date(item.get("date")),
                    deadline="Not provided by source",
                    url=link,
                    description=snippet or raw_title,
                    source=source_label,
                    source_type=source_type,
                    verified=False,
                    availability_status="unverified",
                )
            )
    _cached_api_set(cache_key, records, int(os.getenv("SEARCH_API_CACHE_SECONDS", "21600")))
    return records


async def fetch_tavily_listings(
    client: httpx.AsyncClient,
    *,
    api_key: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    """Scan open web and public social pages via Tavily AI Search API."""
    key = api_key or os.getenv("TAVILY_API_KEY")
    if not key:
        return []
    user_q = (query or "").strip()
    q_text = f"{user_q} Nigeria undergraduate internship SIWES industrial training".strip()
    cache_key = f"tavily:{q_text.lower()}"
    cached = _cached_api_get(cache_key)
    if cached is not None:
        return cached
    try:
        resp = await client.post(
            TAVILY_URL,
            json={
                "api_key": key,
                "query": q_text,
                "search_depth": "basic",
                "max_results": 20,
                "days": 30,
            },
        )
        resp.raise_for_status()
        results = resp.json().get("results") or []
    except Exception as exc:
        logger.info("Tavily API unavailable: %s", type(exc).__name__)
        return []

    records: list[dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        raw_title = _clean_text(item.get("title"), 220)
        link = canonicalize_url(str(item.get("url") or ""))
        content = _clean_text(item.get("content"), 3000)
        if not raw_title or not link.startswith(("https://", "http://")):
            continue
        if not EARLY_CAREER_RE.search(f"{raw_title} {content}"):
            continue
        clean_title, org = _split_title_and_org(raw_title, "Tavily Web & Social")
        category = _classify_category(clean_title, content)
        location, country, is_remote = _infer_nigeria_location(f"{raw_title} {content}", default_nigeria=True)
        records.append(
            _make_record(
                record_id=f"tavily_{hashlib.sha256(link.encode()).hexdigest()[:12]}",
                title=clean_title,
                organization=org,
                location=location,
                country=country,
                is_remote=is_remote,
                category=category,
                employment_type=category if category != "Opportunity" else "Not specified by source",
                publication_date=_parse_rfc_or_iso_date(item.get("published_date")),
                deadline="Not provided by source",
                url=link,
                description=content or raw_title,
                source="Tavily Web & Social",
                source_type="Social & Web Search API",
                verified=False,
                availability_status="unverified",
            )
        )
    _cached_api_set(cache_key, records, int(os.getenv("SEARCH_API_CACHE_SECONDS", "21600")))
    return records
