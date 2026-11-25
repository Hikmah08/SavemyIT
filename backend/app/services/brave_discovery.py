"""Discover and verify Nigeria-relevant internship postings found by Brave."""

from __future__ import annotations

import asyncio
import calendar
import hashlib
import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.services.employer_sources import canonicalize_url

logger = logging.getLogger("savemyit.brave_discovery")
BRAVE_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
LAGOS_TZ = timezone(timedelta(hours=1))
ALLOWED_ATS_HOSTS = (
    "myworkdayjobs.com", "greenhouse.io", "lever.co", "workable.com",
    "ashbyhq.com", "smartrecruiters.com", "jobvite.com", "successfactors.com",
)
_cached_records: list[dict[str, Any]] = []
_cache_expires_at = 0.0


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.parts.append(text)


def _plain_text(value: Any) -> str:
    parser = _Text()
    parser.feed(str(value or ""))
    return " ".join(parser.parts)


def _postings(html: str) -> list[dict[str, Any]]:
    matches = re.findall(
        r"<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script\s*>",
        html, flags=re.I | re.S,
    )
    found: list[dict[str, Any]] = []
    for raw in matches:
        try:
            node = json.loads(unescape(raw).strip())
        except (ValueError, TypeError):
            continue
        candidates = node if isinstance(node, list) else node.get("@graph", [node]) if isinstance(node, dict) else []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            kind = item.get("@type")
            kinds = [kind] if isinstance(kind, str) else kind if isinstance(kind, list) else []
            if "JobPosting" in kinds:
                found.append(item)
    return found


def _host_allowed(host: str) -> bool:
    return any(host == domain or host.endswith("." + domain) for domain in ALLOWED_ATS_HOSTS)


def _date(raw: Any) -> date | None:
    try:
        return date.fromisoformat(str(raw)[:10]) if raw else None
    except ValueError:
        return None


def _strings(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_strings(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(_strings(v) for v in value)
    return str(value or "")


def _make_record(result: dict[str, Any], posting: dict[str, Any], today: date) -> dict[str, Any] | None:
    title = str(posting.get("title") or "").strip()
    hiring = posting.get("hiringOrganization") or {}
    organization = str(hiring.get("name") or "").strip() if isinstance(hiring, dict) else ""
    result_url = canonicalize_url(str(result.get("url") or ""))
    posting_url = canonicalize_url(str(posting.get("url") or result_url))
    parts = urlsplit(posting_url)
    if not title or not organization or not posting_url or parts.scheme != "https" or not _host_allowed(parts.hostname or ""):
        return None
    if urlsplit(result_url).hostname != parts.hostname:
        return None

    description = _plain_text(posting.get("description"))
    employment = _strings(posting.get("employmentType"))
    role_signal = f"{title} {employment}".lower()
    if not any(word in role_signal for word in ("intern", "siwes", "industrial training", "student placement")):
        return None

    locations = posting.get("jobLocation") or []
    if not isinstance(locations, list):
        locations = [locations]
    location_text = _strings(locations).lower()
    applicant_text = _strings(posting.get("applicantLocationRequirements")).lower()
    remote = str(posting.get("jobLocationType") or "").upper() == "TELECOMMUTE"
    nigeria_location = "nigeria" in location_text
    remote_nigeria_ok = remote and any(term in applicant_text for term in ("nigeria", "worldwide", "africa"))
    if not (nigeria_location or remote_nigeria_ok):
        return None

    published = _date(posting.get("datePosted"))
    deadline = _date(posting.get("validThrough"))
    availability = "closed" if deadline and deadline < today else "open"
    source_id = str(((posting.get("identifier") or {}).get("value") if isinstance(posting.get("identifier"), dict) else posting.get("identifier")) or "").strip()
    if not source_id:
        source_id = hashlib.sha256(posting_url.encode()).hexdigest()[:20]
    return {
        "id": f"brave_{source_id}", "title": title, "organization": organization,
        "department": None, "location": "Nigeria" if nigeria_location else "Remote (Nigeria eligibility stated)",
        "country": "Nigeria", "is_remote": remote, "industry": "Not specified by source",
        "category": "SIWES / Industrial Training" if any(x in role_signal for x in ("siwes", "industrial training")) else "Internship",
        "employment_type": employment or "Not specified by source", "eligible_levels": [],
        "duration": None, "compensation": None,
        "publication_date": published.isoformat() if published else None,
        "deadline": deadline.isoformat() if deadline else "Not provided by source",
        "url": posting_url, "description": description[:5000], "requirements": [],
        "preferred_skills": [], "source": f"Official employer posting (found via Brave)",
        "source_type": "Official Employer", "verified": True,
        "discovery_metadata": {
            "availability_status": availability,
            "verification_status": "official_ats_jobposting_jsonld",
            "source_id": source_id, "original_post_url": posting_url,
            "discovered_via": "Brave Search API", "last_verified": today.isoformat(),
        },
    }


async def fetch_brave_verified_listings(
    client: httpx.AsyncClient,
    *,
    api_key: str | None = None,
    include_closed: bool = False,
    limit: int = 20,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Search public web results, then accept only recent Nigeria-eligible ATS postings."""
    global _cached_records, _cache_expires_at
    key = api_key or os.getenv("BRAVE_SEARCH_API_KEY")
    now = datetime.now(timezone.utc).timestamp()
    if not key or os.getenv("BRAVE_SEARCH_ENABLED", "false").lower() not in {"1", "true", "yes"}:
        return []
    if now < _cache_expires_at:
        return [r for r in _cached_records if include_closed or r["discovery_metadata"]["availability_status"] != "closed"][:limit]
    try:
        response = await client.get(
            BRAVE_SEARCH_URL,
            headers={"Accept": "application/json", "X-Subscription-Token": key},
            params={
                "q": 'Nigeria undergraduate internship OR SIWES OR "industrial training" employer careers',
                "country": "NG", "search_lang": "en", "count": min(max(limit, 1), 20), "freshness": "pm",
            },
        )
        response.raise_for_status()
        results = (response.json().get("web") or {}).get("results") or []
        verified: list[dict[str, Any]] = []
        current_day = today or datetime.now(LAGOS_TZ).date()
        cutoff_year, cutoff_month = current_day.year, current_day.month - 4
        while cutoff_month <= 0:
            cutoff_month += 12
            cutoff_year -= 1
        cutoff = date(cutoff_year, cutoff_month, min(current_day.day, calendar.monthrange(cutoff_year, cutoff_month)[1]))

        async def verify(result: dict[str, Any]) -> dict[str, Any] | None:
            url = canonicalize_url(str(result.get("url") or ""))
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not _host_allowed(parsed.hostname or ""):
                return None
            try:
                page = await client.get(url, follow_redirects=False)
                page.raise_for_status()
                if urlsplit(str(page.url)).hostname != parsed.hostname:
                    return None
                for posting in _postings(page.text):
                    record = _make_record(result, posting, current_day)
                    if not record:
                        continue
                    posted = _date(record.get("publication_date"))
                    if not posted or posted < cutoff or posted > current_day:
                        continue
                    return record
            except Exception as exc:
                logger.debug("Brave result source unavailable: %s", exc)
            return None

        records = await asyncio.gather(*(verify(item) for item in results[:limit] if isinstance(item, dict)))
        seen: set[str] = set()
        for record in records:
            if not record:
                continue
            url = record["url"]
            if url not in seen:
                seen.add(url)
                verified.append(record)
        _cached_records = verified
        _cache_expires_at = now + 86400
        return [r for r in verified if include_closed or r["discovery_metadata"]["availability_status"] != "closed"][:limit]
    except Exception as exc:
        logger.info("Brave Search API unavailable: %s", exc)
        return []
