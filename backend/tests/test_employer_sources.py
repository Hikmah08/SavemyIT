import asyncio
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.services.employer_sources import (
    SHELL_SIWES_URL,
    _ChevronSearchParser,
    _json_ld_job_postings,
    _make_chevron_record,
    canonicalize_url,
    fetch_chevron_listings,
    fetch_evergreen_employer_pages,
)
from app.services.opportunity_discovery import OpportunityDiscoveryService


def _chevron_posting(deadline="2026-12-01"):
    return {
        "@type": "JobPosting",
        "title": "NMA Undergraduate Internship - Jan 2027",
        "datePosted": "2026-11-11",
        "description": (
            "Chevron Nigeria Limited is an energy company. Nigerian undergraduate students "
            "must submit a SIWES recommendation letter. Application window close on "
            "Tuesday, December 01, 2026."
        ),
        "employmentType": "Intern (Fixed Term)",
        "identifier": {"value": "R000075001"},
        "url": "https://careers.chevron.com/job/lekki/nma-undergraduate-internship/38138/103152674816?source=LinkedIn",
        "hiringOrganization": {"name": "Chevron"},
        "jobLocation": [{
            "address": {
                "addressLocality": "Lekki",
                "addressRegion": "Lagos",
                "addressCountry": "Nigeria",
            }
        }],
        "validThrough": deadline,
    }


def test_chevron_search_parser_reads_current_source_index_links():
    parser = _ChevronSearchParser()
    parser.feed(
        '<ul><li><a href="/job/lekki/intern/38138/103152674816" '
        'data-job-id="103152674816"><h2>Undergraduate Internship</h2>'
        '<span class="job-location">Lekki, Nigeria</span></a></li></ul>'
    )

    assert parser.jobs == [{
        "href": "/job/lekki/intern/38138/103152674816",
        "source_id": "103152674816",
        "title": "Undergraduate Internship",
        "location": "Lekki, Nigeria",
    }]


def test_chevron_record_preserves_employer_facts_and_missing_fields():
    record = _make_chevron_record(
        {"href": "/job/lekki/intern/38138/103152674816", "source_id": "103152674816"},
        _chevron_posting(),
        date(2026, 11, 23),
    )

    assert record["id"] == "chevron_R000075001"
    assert record["title"] == "NMA Undergraduate Internship - Jan 2027"
    assert record["organization"] == "Chevron"
    assert record["publication_date"] == "2026-11-11"
    assert record["deadline"] == "2026-12-01"
    assert record["compensation"] is None
    assert record["duration"] is None
    assert record["eligible_levels"] == ["Undergraduate"]
    assert record["requirements"] == [
        "Submit the institution's SIWES recommendation letter, as stated in the employer listing."
    ]
    assert record["discovery_metadata"]["availability_status"] == "open"
    assert record["discovery_metadata"]["source_id"] == "R000075001"
    assert record["discovery_metadata"]["original_post_url"] == record["url"]


def test_chevron_record_marks_source_deadline_as_closed_and_rejects_other_hosts():
    closed = _make_chevron_record(
        {"href": "/job/lekki/intern/38138/103152674816"},
        _chevron_posting("2026-11-01"),
        date(2026, 11, 23),
    )
    foreign = _chevron_posting()
    foreign["url"] = "https://fake.example/chevron-job"

    assert closed["discovery_metadata"]["availability_status"] == "closed"
    assert _make_chevron_record({"href": "/job/lekki/intern/1"}, foreign, date(2026, 11, 23)) is None


def test_json_ld_ignores_invalid_json_and_non_job_records():
    html = (
        '<script type="application/ld+json">{broken</script>'
        '<script type="application/ld+json">{"@type":"Organization"}</script>'
        '<script type="application/ld+json">{"@type":"JobPosting","title":"Role"}</script>'
    )

    assert _json_ld_job_postings(html) == [{"@type": "JobPosting", "title": "Role"}]


def test_canonical_url_drops_tracking_and_fragment():
    assert canonicalize_url("HTTPS://CAREERS.CHEVRON.COM/job/role/?source=LinkedIn#apply") == (
        "https://careers.chevron.com/job/role"
    )


def test_live_chevron_fetch_reads_index_then_official_job_posting():
    future_deadline = (date.today() + timedelta(days=30)).isoformat()
    index_html = (
        '<a href="/job/lekki/intern/38138/103152674816" data-job-id="103152674816">'
        '<h2>NMA Undergraduate Internship - Jan 2027</h2>'
        '<span class="job-location">Lekki, Nigeria</span></a>'
    )
    detail_html = (
        '<script type="application/ld+json">'
        + __import__("json").dumps(_chevron_posting(deadline=future_deadline))
        + "</script>"
    )

    class FakeClient:
        async def get(self, url):
            return SimpleNamespace(
                text=index_html if "search-jobs" in url else detail_html,
                url=url,
                raise_for_status=lambda: None,
            )

    records = asyncio.run(fetch_chevron_listings(FakeClient()))

    assert [record["id"] for record in records] == ["chevron_R000075001"]
    assert records[0]["discovery_metadata"]["availability_status"] == "open"


def test_evergreen_pages_are_verified_without_claiming_open_jobs():
    source_text = {
        "shell.com.ng": "Student Industrial Training SIWES for Nigerian students",
        "seplatenergy.com": "Seplat Energy Undergraduate Internship Scheme. The internship program is open to university students who have completed at least one year of their undergraduate degree. Internships may last for 3, 6 or 12 months. Applicants will be required to present SIWES letters issued by their Heads of Department addressed to SEPLAT HR.",
        "mtn.ng": "Careers vacancies are advertised when roles become available",
        "careers.microsoft.com": "Nigeria University Interns Engineering MCAPS. Candidate must have the right to work in Nigeria.",
    }

    class FakeClient:
        async def get(self, url):
            host = url.split("/")[2]
            body = next((value for key, value in source_text.items() if key in host), "")
            return SimpleNamespace(
                text=body,
                url=url,
                raise_for_status=lambda: None,
            )

    records = asyncio.run(fetch_evergreen_employer_pages(FakeClient()))
    by_id = {record["id"]: record for record in records}

    assert by_id["shell_ng_siwes"]["discovery_metadata"]["availability_status"] == "evergreen_program"
    assert by_id["seplat_ng_undergraduate_internship"]["discovery_metadata"]["availability_status"] == "evergreen_program"
    assert by_id["seplat_ng_undergraduate_internship"]["duration"] == "3, 6 or 12 months"
    assert "completed at least one year" in by_id["seplat_ng_undergraduate_internship"]["requirements"][0]
    assert by_id["seplat_ng_undergraduate_internship"]["url"] == "https://forms.office.com/r/74pgSBd18F"
    assert by_id["seplat_ng_undergraduate_internship"]["discovery_metadata"]["original_post_url"] == "https://www.seplatenergy.com/careers/career-opportunities"
    assert by_id["mtn_ng_careers"]["discovery_metadata"]["availability_status"] == "evergreen_portal"
    assert by_id["microsoft_ng_university_internships"]["discovery_metadata"]["availability_status"] == "evergreen_program"
    assert by_id["microsoft_ng_university_internships"]["eligible_levels"] == ["Bachelor's, master's, MBA or PhD student"]
    assert all(record["publication_date"] is None for record in records)
    assert all(record["compensation"] is None for record in records)
    assert all(record["deadline"] == "Not provided by source" for record in records)


def test_shell_record_keeps_info_source_separate_from_application_form():
    source_text = "Student Industrial Training SIWES for Nigerian students"

    class FakeClient:
        async def get(self, url):
            return SimpleNamespace(
                text=source_text,
                url=url,
                raise_for_status=lambda: None,
            )

    shell = next(
        record for record in asyncio.run(fetch_evergreen_employer_pages(FakeClient()))
        if record["id"] == "shell_ng_siwes"
    )

    assert shell["url"].startswith("https://forms.office.com/")
    assert shell["discovery_metadata"]["original_post_url"] == SHELL_SIWES_URL


def _shell_record(page_text: str):
    class FakeClient:
        async def get(self, url):
            body = page_text if "shell.com.ng" in url else ""
            return SimpleNamespace(text=body, url=url, raise_for_status=lambda: None)

    records = asyncio.run(fetch_evergreen_employer_pages(FakeClient()))
    return next((r for r in records if r["id"] == "shell_ng_siwes"), None)


def test_shell_title_only_page_is_listed_without_unconfirmed_eligibility():
    # Shell's page is client-rendered; the server HTML carries only the title.
    shell = _shell_record(
        "<title>Shell Nigeria Student Industrial Training and Internship Programme (SIWES) | Shell Nigeria</title>"
    )
    assert shell is not None
    assert shell["discovery_metadata"]["availability_status"] == "evergreen_program"
    assert shell["requirements"] == []
    assert shell["eligible_levels"] == []
    assert "could not be read automatically" in shell["description"]


def test_shell_details_shown_only_when_page_confirms_them():
    shell = _shell_record("Student Industrial Training SIWES for Nigerian students")
    assert shell["eligible_levels"] == ["Undergraduate"]
    assert any("CGPA" in r for r in shell["requirements"])


def test_shell_page_without_siwes_programme_is_not_listed():
    assert _shell_record("Shell Nigeria careers home") is None


def test_unverified_external_listings_are_opt_in(monkeypatch):
    internship = {
        "title": "Remote Undergraduate Internship",
        "company_name": "Example Employer",
        "description": "Remote internship for current undergraduate students",
        "tags": ["internship"],
        "location": "Remote Nigeria",
        "url": "https://jobs.example.test/intern",
        "slug": "remote-undergraduate-internship",
        "created_at": (datetime.now(timezone.utc) - timedelta(days=5)).timestamp(),
        "job_types": ["Internship"],
        "remote": True,
    }

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            if "search-jobs" in url:
                body = ""
            elif "shell.com.ng" in url:
                body = "Student Industrial Training SIWES Nigerian students"
            elif "seplatenergy.com" in url:
                body = "Internship undergraduate students"
            elif "mtn.ng" in url:
                body = "Careers vacancies"
            elif "careers.microsoft.com" in url:
                body = "Nigeria University Interns Engineering MCAPS. Candidate must have the right to work in Nigeria."
            else:
                body = ""
            return SimpleNamespace(
                text=body,
                url=url,
                raise_for_status=lambda: None,
                status_code=200,
                json=lambda: {"data": [internship]},
            )

    monkeypatch.setattr("app.services.opportunity_discovery.httpx.AsyncClient", FakeClient)

    async def search(include_unverified):
        return await OpportunityDiscoveryService.search_opportunities(
            strict_recency=True,
            undergraduate_only=True,
            include_unverified=include_unverified,
        )

    default_records = asyncio.run(search(False))
    all_records = asyncio.run(search(True))

    assert not any(record["source"] == "Arbeitnow" for record in default_records)
    unverified = next(record for record in all_records if record["source"] == "Arbeitnow")
    assert unverified["verified"] is False
    assert unverified["url"] == internship["url"]
