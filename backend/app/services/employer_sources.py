"""Live, source-first adapters for official Nigerian employer career pages."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

logger = logging.getLogger("savemyit.employer_sources")
LAGOS_TZ = timezone(timedelta(hours=1))

CHEVRON_SEARCH_URL = (
    "https://careers.chevron.com/search-jobs?acm=ALL&alrpm=2328926&"
    "ascf=%5B%7B%22key%22%3A%22ALL%22"
)
SHELL_SIWES_URL = (
    "https://www.shell.com.ng/careers/students-and-graduates/"
    "student-industrial-training-and-internship-program.html"
)
SHELL_SIWES_APPLICATION_URL = (
    "https://forms.office.com/pages/responsepage.aspx?"
    "id=qJYe29qjKkSTCyNcrCTNXPkb7ZRWe2RAlDfUbyoMvttURjRRU0JWWFc2UUZSNDRXQ0VCVTFWS0tPVC4u&route=shorturl"
)
MTN_CAREERS_URL = "https://www.mtn.ng/careers-home/"
SEPLAT_CAREERS_URL = (
    "https://www.seplatenergy.com/careers/career-opportunities/"
)
SEPLAT_INTERNSHIP_APPLICATION_URL = "https://forms.office.com/r/74pgSBd18F"
MICROSOFT_NIGERIA_INTERNSHIP_URL = (
    "https://careers.microsoft.com/v2/global/en/internship_eligibility"
)


def canonicalize_url(url: str) -> str:
    """Normalize tracking parameters and fragments for stable source identity."""
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return ""
    host = parts.netloc.lower()
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if path != "/":
        path = path.rstrip("/")
    kept_query = [
        pair for pair in parts.query.split("&")
        if pair and not pair.lower().startswith(("utm_", "source=", "fbclid=", "gclid="))
    ]
    return urlunsplit((parts.scheme.lower(), host, path, "&".join(kept_query), ""))


class _ChevronSearchParser(HTMLParser):
    """Extract job links and their visible title/location from Chevron's index."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.jobs: list[dict[str, str]] = []
        self.current: dict[str, str] | None = None
        self.capture: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        href = values.get("href") or ""
        if tag == "a" and "/job/" in href and "careers.chevron.com" in urljoin(
            "https://careers.chevron.com", href
        ):
            self.current = {"href": href, "source_id": values.get("data-job-id") or ""}
        elif self.current and tag == "h2":
            self.capture = "title"
            self.current.setdefault("title", "")
        elif self.current and tag == "span" and "job-location" in (values.get("class") or ""):
            self.capture = "location"
            self.current.setdefault("location", "")

    def handle_data(self, data: str) -> None:
        if self.current is not None and self.capture:
            self.current[self.capture] = (self.current.get(self.capture, "") + data).strip()

    def handle_endtag(self, tag: str) -> None:
        if tag in {"h2", "span"}:
            self.capture = None
        elif tag == "a" and self.current is not None:
            if self.current.get("title"):
                self.jobs.append(self.current)
            self.current = None
            self.capture = None


class _PlainTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.parts.append(text)


def _plain_text(value: Any) -> str:
    parser = _PlainTextParser()
    parser.feed(str(value or ""))
    return " ".join(parser.parts)


def _json_ld_job_postings(document: str) -> list[dict[str, Any]]:
    postings: list[dict[str, Any]] = []
    for match in re.finditer(
        r"<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script\s*>",
        document,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        try:
            data = json.loads(unescape(match.group(1)).strip())
        except (json.JSONDecodeError, TypeError):
            continue
        candidates = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            kinds = candidate.get("@type", [])
            if isinstance(kinds, str):
                kinds = [kinds]
            if "JobPosting" in kinds:
                postings.append(candidate)
    return postings


def _date_value(value: Any) -> str | None:
    if not value:
        return None
    raw = str(value).strip()
    try:
        return date.fromisoformat(raw[:10]).isoformat()
    except ValueError:
        for fmt in ("%A, %B %d, %Y", "%B %d, %Y"):
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                pass
    return None


def _deadline_from_description(description: str) -> str | None:
    match = re.search(
        r"(?:close on|closing date\s*:?|deadline\s*:?)[^A-Za-z]{0,20}"
        r"([A-Za-z]+,?\s+[A-Za-z]+\s+\d{1,2},\s+\d{4})",
        description,
        flags=re.IGNORECASE,
    )
    return _date_value(match.group(1)) if match else None


def _job_location(posting: dict[str, Any]) -> tuple[str, str]:
    locations = posting.get("jobLocation") or []
    if isinstance(locations, dict):
        locations = [locations]
    for item in locations:
        address = (item.get("address") or {}) if isinstance(item, dict) else {}
        country = address.get("addressCountry") or "Not specified by source"
        if isinstance(country, dict):
            country = country.get("name") or country.get("@id") or "Not specified by source"
        pieces = [address.get("addressLocality"), address.get("addressRegion"), country]
        location = ", ".join(str(piece) for piece in pieces if piece and piece != "Not specified by source")
        return location or str(country), str(country)
    return "Not specified by source", "Not specified by source"


def _make_chevron_record(index_item: dict[str, str], posting: dict[str, Any], now: date) -> dict[str, Any] | None:
    title = str(posting.get("title") or index_item.get("title") or "").strip()
    url = canonicalize_url(str(posting.get("url") or urljoin("https://careers.chevron.com", index_item["href"])))
    if not title or not url or urlsplit(url).hostname != "careers.chevron.com":
        return None
    identifier = posting.get("identifier") or {}
    source_id = str(identifier.get("value") or index_item.get("source_id") or "").strip()
    if not source_id:
        source_id = url.rsplit("/", 1)[-1]
    description = _plain_text(posting.get("description"))
    publication_date = _date_value(posting.get("datePosted"))
    if publication_date and date.fromisoformat(publication_date) > now:
        return None
    deadline = _date_value(posting.get("validThrough")) or _deadline_from_description(description)
    availability = "closed" if deadline and deadline < now.isoformat() else "open"
    location, country = _job_location(posting)
    employment_type = posting.get("employmentType") or "Not specified by source"
    if isinstance(employment_type, list):
        employment_type = ", ".join(str(item) for item in employment_type)
    organization = (posting.get("hiringOrganization") or {}).get("name") or "Not specified by source"
    source_date = datetime.now(LAGOS_TZ).date().isoformat()
    requirements = []
    if "recommendation letter" in description.lower() and "siwes" in description.lower():
        requirements.append("Submit the institution's SIWES recommendation letter, as stated in the employer listing.")
    eligible_levels = []
    if "undergraduate" in description.lower():
        eligible_levels.append("Undergraduate")
    if "national diploma" in description.lower() or re.search(r"\bND\b", description):
        eligible_levels.append("National Diploma")
    if "higher national diploma" in description.lower() or re.search(r"\bHND\b", description):
        eligible_levels.append("Higher National Diploma")
    is_internship = "intern" in (str(employment_type) + " " + title).lower()
    is_siwes = "siwes" in description.lower() or "industrial training" in description.lower()
    return {
        "id": f"chevron_{source_id}",
        "title": title,
        "organization": str(organization),
        "department": None,
        "location": location,
        "country": country,
        "is_remote": str(posting.get("jobLocationType", "")).upper() == "TELECOMMUTE",
        "industry": "Energy" if "energy company" in description.lower() else "Not specified by source",
        "category": "SIWES / Industrial Training" if is_siwes else "Internship" if is_internship else "Opportunity",
        "employment_type": str(employment_type),
        "eligible_levels": eligible_levels,
        "duration": None,
        "compensation": None,
        "publication_date": publication_date,
        "deadline": deadline or "Not provided by source",
        "url": url,
        "description": description,
        "requirements": requirements,
        "preferred_skills": [],
        "source": "Chevron Official Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": {
            "availability_status": availability,
            "verification_status": "official_employer_job_posting",
            "source_id": source_id,
            "original_post_url": url,
            "last_verified": source_date,
        },
    }


async def fetch_chevron_listings(
    client: httpx.AsyncClient,
    *,
    include_closed: bool = False,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Read Chevron's live Nigeria search index and employer-published JobPosting JSON-LD."""
    try:
        response = await client.get(CHEVRON_SEARCH_URL)
        response.raise_for_status()
        parser = _ChevronSearchParser()
        parser.feed(response.text)
        today = datetime.now(LAGOS_TZ).date()

        async def load(item: dict[str, str]) -> dict[str, Any] | None:
            detail_url = urljoin("https://careers.chevron.com", item["href"])
            if urlsplit(detail_url).hostname != "careers.chevron.com":
                return None
            try:
                detail = await client.get(detail_url)
                detail.raise_for_status()
                for posting in _json_ld_job_postings(detail.text):
                    record = _make_chevron_record(item, posting, today)
                    if record and (include_closed or record["discovery_metadata"]["availability_status"] != "closed"):
                        return record
            except Exception as exc:
                logger.info("Chevron job detail unavailable (%s): %s", item.get("source_id", "unknown"), exc)
            return None

        records = await asyncio.gather(*(load(item) for item in parser.jobs[:limit]))
        return [record for record in records if record]
    except Exception as exc:
        logger.warning("Chevron official careers feed unavailable: %s", exc)
        return []


async def fetch_evergreen_employer_pages(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    """Return official program/career portals only while their source pages are reachable."""
    sources = [
        {
            "id": "shell_ng_siwes",
            "title": "Student Industrial Training and Internship Programme (SIWES)",
            "organization": "Shell Nigeria",
            "source_url": SHELL_SIWES_URL,
            "application_url": SHELL_SIWES_APPLICATION_URL,
            # Shell now renders this page client-side, so the server HTML may contain only
            # the title. The title is enough to confirm the programme page exists; the
            # eligibility details below are only shown when the page text confirms them.
            "needles": ("student industrial training", "siwes"),
            "detail_needles": ("nigerian students",),
            "unconfirmed_description": "Shell Nigeria's official SIWES programme page is live, but its eligibility details could not be read automatically. Check the page for current eligibility, intake window and closing date before applying.",
            "status": "evergreen_program",
            "category": "SIWES / Industrial Training",
            "description": "Shell's official SIWES page publishes programme information and an application form for Nigerian undergraduate students. The page does not state the current intake window or a closing date; confirm the current cycle with Shell before applying.",
            "eligible_levels": ["Undergraduate"],
            "requirements": [
                "Be a Nigerian citizen enrolled full-time in an undergraduate programme at a Nigerian university or polytechnic.",
                "Have school authorization and approval for industrial training.",
                "Meet the stated minimum CGPA: 3.5/5.0 for university students or 3.0/4.0 for polytechnic students.",
            ],
        },
        {
            "id": "seplat_ng_undergraduate_internship",
            "title": "Seplat Energy Undergraduate Internship Scheme",
            "organization": "Seplat Energy",
            "source_url": SEPLAT_CAREERS_URL,
            "application_url": SEPLAT_INTERNSHIP_APPLICATION_URL,
            "needles": ("internship", "undergraduate"),
            "status": "evergreen_program",
            "category": "SIWES / Industrial Training",
            "description": "Seplat Energy's official page describes its undergraduate internship scheme and links to an application form. The page gives no current intake dates or closing date; verify that the form is accepting applications before applying.",
            "eligible_levels": ["Undergraduate"],
            "duration": "3, 6 or 12 months",
            "requirements": [
                "University students must have completed at least one year of their undergraduate degree.",
                "Present a SIWES letter issued by the Head of Department and addressed to SEPLAT HR.",
            ],
        },
        {
            "id": "mtn_ng_careers",
            "title": "Official careers and vacancies portal",
            "organization": "MTN Nigeria",
            "source_url": MTN_CAREERS_URL,
            "application_url": MTN_CAREERS_URL,
            "needles": ("careers", "vacancies"),
            "status": "evergreen_portal",
            "category": "Career portal",
            "description": "MTN Nigeria's official careers portal. Vacancy availability changes; the employer says roles are advertised when vacancies are available. No specific opening or student eligibility is claimed here.",
            "eligible_levels": [],
        },
        {
            "id": "microsoft_ng_university_internships",
            "title": "Nigeria University Interns (Engineering / MCAPS)",
            "organization": "Microsoft",
            "source_url": MICROSOFT_NIGERIA_INTERNSHIP_URL,
            "application_url": MICROSOFT_NIGERIA_INTERNSHIP_URL,
            "needles": ("nigeria", "university interns engineering", "right to work in nigeria"),
            "status": "evergreen_program",
            "category": "Internship",
            "description": "Microsoft's official internship eligibility page lists University Interns Engineering and MCAPS categories for Nigeria. This page provides program rules, not a specific open role or deadline; check current listings for availability and role-specific requirements.",
            "eligible_levels": ["Bachelor's, master's, MBA or PhD student"],
            "requirements": [
                "Be enrolled in a relevant bachelor's, master's, MBA or PhD programme.",
                "Have the legal right to work in Nigeria and meet the role's English-language requirement.",
                "Engineering interns must have at least one additional academic term remaining after the internship.",
            ],
        },
    ]
    today = datetime.now(LAGOS_TZ).date().isoformat()

    async def check(source: dict[str, Any]) -> dict[str, Any] | None:
        try:
            response = await client.get(source["source_url"])
            response.raise_for_status()
            if urlsplit(str(response.url)).hostname != urlsplit(source["source_url"]).hostname:
                return None
            body = _plain_text(response.text).lower()
            if not all(needle in body for needle in source["needles"]):
                return None
            details_confirmed = all(needle in body for needle in source.get("detail_needles", ()))
            return {
                "id": source["id"],
                "title": source["title"],
                "organization": source["organization"],
                "department": None,
                "location": "Nigeria",
                "country": "Nigeria",
                "is_remote": False,
                "industry": "Not specified by source",
                "category": source["category"],
                "employment_type": "Not specified by source",
                "eligible_levels": source["eligible_levels"] if details_confirmed else [],
                "duration": source.get("duration"),
                "compensation": None,
                "publication_date": None,
                "deadline": "Not provided by source",
                "url": canonicalize_url(source["application_url"]),
                "description": source["description"] if details_confirmed else source["unconfirmed_description"],
                "requirements": source.get("requirements", []) if details_confirmed else [],
                "preferred_skills": [],
                "source": f"{source['organization']} Official Careers",
                "source_type": "Official Employer",
                "verified": True,
                "discovery_metadata": {
                    "availability_status": source["status"],
                    "verification_status": "official_employer_program_or_career_page",
                    "source_id": source["id"],
                    "original_post_url": canonicalize_url(source["source_url"]),
                    "last_verified": today,
                },
            }
        except Exception as exc:
            logger.info("Employer career page unavailable (%s): %s", source["id"], exc)
            return None

    records = await asyncio.gather(*(check(source) for source in sources))
    return [record for record in records if record]
