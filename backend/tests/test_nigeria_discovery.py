"""Tests for Nigerian RSS/ATS adapters and Web/Social discovery APIs (JSearch, Serper, Tavily)."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.services import nigeria_discovery, opportunity_discovery


def test_parse_rss_items_splits_org_and_excludes_non_internship_internal_words():
    today_rfc = datetime.now(timezone.utc).strftime("%a, %d %b %Y 10:00:00 GMT")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Software Engineering Intern at Paystack Nigeria</title>
        <link>https://www.myjobmag.com/jobs/software-intern-paystack?utm_source=rss</link>
        <pubDate>{today_rfc}</pubDate>
        <description>&lt;p&gt;Join our Lagos engineering team for a 6-month internship.&lt;/p&gt;</description>
      </item>
      <item>
        <title>Internal Security Officer at Lily Hospitals</title>
        <link>https://www.myjobmag.com/jobs/internal-security-officer</link>
        <pubDate>{today_rfc}</pubDate>
        <description>Manage internal hospital operations.</description>
      </item>
    </channel></rss>"""

    feed = {
        "id_prefix": "mjm",
        "url": "https://www.myjobmag.com/jobsxml.xml",
        "source": "MyJobMag",
        "source_type": "Nigerian Job Board",
        "nigeria_native": "1",
    }
    records = nigeria_discovery.parse_rss_items(xml, feed)
    assert len(records) == 1
    rec = records[0]
    assert rec["title"] == "Software Engineering Intern"
    assert rec["organization"] == "Paystack Nigeria"
    assert rec["location"] == "Lagos, Nigeria"
    assert rec["category"] == "Internship"
    assert rec["url"] == "https://www.myjobmag.com/jobs/software-intern-paystack"
    assert rec["verified"] is False
    assert rec["discovery_metadata"]["availability_status"] == "unverified"


def test_nigeria_ats_moniepoint_greenhouse_parses_verified_nigeria_roles():
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT12:00:00Z")

    class FakeClient:
        async def get(self, url):
            return SimpleNamespace(
                status_code=200,
                raise_for_status=lambda: None,
                json=lambda: {
                    "jobs": [
                        {
                            "id": 9001,
                            "title": "Software Engineering Intern",
                            "absolute_url": "https://job-boards.eu.greenhouse.io/moniepoint/jobs/9001",
                            "location": {"name": "Lagos, Nigeria"},
                            "updated_at": today_iso,
                            "content": "<p>Undergraduate internship in Nigeria.</p>",
                        },
                        {
                            "id": 9002,
                            "title": "Senior Staff Counsel",
                            "absolute_url": "https://job-boards.eu.greenhouse.io/moniepoint/jobs/9002",
                            "location": {"name": "Lagos, Nigeria"},
                            "updated_at": today_iso,
                            "content": "<p>Legal leadership role.</p>",
                        },
                    ]
                },
            )

    records = asyncio.run(nigeria_discovery.fetch_nigeria_ats_listings(FakeClient()))
    assert len(records) == 1
    assert records[0]["id"] == "moniepoint_9001"
    assert records[0]["verified"] is True
    assert records[0]["source"] == "Moniepoint Official Careers"
    assert records[0]["discovery_metadata"]["availability_status"] == "open"


def test_jsearch_serper_and_tavily_adapters_normalize_social_and_web_results(monkeypatch):
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT09:00:00Z")
    today_date = datetime.now(timezone.utc).date().isoformat()
    nigeria_discovery.clear_nigeria_api_cache()

    class FakeClient:
        calls = {"jsearch": 0, "serper": 0, "tavily": 0}

        async def get(self, url, **kwargs):
            if "jsearch" in url:
                self.calls["jsearch"] += 1
                assert kwargs["params"]["country"] == "ng"
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: {
                        "data": [{
                            "job_id": "abc123",
                            "job_title": "Data Science Intern",
                            "employer_name": "Kuda Bank",
                            "job_city": "Lagos",
                            "job_state": "Lagos State",
                            "job_country": "NG",
                            "job_is_remote": False,
                            "job_apply_link": "https://ng.linkedin.com/jobs/view/123",
                            "job_publisher": "LinkedIn",
                            "job_employment_type": "INTERN",
                            "job_posted_at_datetime_utc": today_iso,
                            "job_description": "Undergraduate internship in Lagos.",
                        }]
                    },
                )
            raise AssertionError(f"Unexpected GET {url}")

        async def post(self, url, **kwargs):
            if "serper" in url:
                self.calls["serper"] += 1
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: {
                        "organic": [
                            {
                                "title": "SIWES Engineering Placement at Andela",
                                "link": "https://x.com/andeladev/status/999",
                                "snippet": "Applications open for Nigerian students in Abuja.",
                                "date": today_date,
                            },
                        ]
                    },
                )
            if "tavily" in url:
                self.calls["tavily"] += 1
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: {
                        "results": [
                            {
                                "title": "Flutterwave Undergraduate Internship 2026",
                                "url": "https://interns.ng/flutterwave-2026",
                                "content": "Paid software and product internship in Lagos, Nigeria.",
                                "published_date": today_date,
                            }
                        ]
                    },
                )
            raise AssertionError(f"Unexpected POST {url}")

    fc = FakeClient()
    j = asyncio.run(nigeria_discovery.fetch_jsearch_listings(fc, api_key="k1"))
    s = asyncio.run(nigeria_discovery.fetch_serper_listings(fc, api_key="k2"))
    t = asyncio.run(nigeria_discovery.fetch_tavily_listings(fc, api_key="k3"))
    # Subsequent identical queries hit the in-process API cache.
    asyncio.run(nigeria_discovery.fetch_jsearch_listings(fc, api_key="k1"))
    asyncio.run(nigeria_discovery.fetch_serper_listings(fc, api_key="k2"))
    asyncio.run(nigeria_discovery.fetch_tavily_listings(fc, api_key="k3"))

    assert fc.calls == {"jsearch": 1, "serper": 2, "tavily": 1}  # serper runs 2 targeted queries once
    assert j[0]["source"] == "JSearch (Google Jobs)"
    assert j[0]["location"] == "Lagos, Lagos State, Nigeria"
    assert s[0]["source"] == "Serper (X / Twitter)"
    assert s[0]["category"] == "SIWES / Industrial Training"
    assert t[0]["source"] == "Tavily Web & Social"
    assert t[0]["location"] == "Lagos, Nigeria"


def test_nigeria_results_prioritized_over_global_and_allowed_for_application_studio(monkeypatch):
    today_date = datetime.now(timezone.utc).date().isoformat()

    async def no_employer():
        return []

    async def fake_nigeria_free():
        return [
            {
                "id": "mjm_1",
                "title": "Accounting Intern",
                "organization": "PwC Nigeria",
                "department": None,
                "location": "Lagos, Nigeria",
                "country": "Nigeria",
                "is_remote": False,
                "industry": "Accounting",
                "category": "Internship",
                "employment_type": "Internship",
                "eligible_levels": ["Undergraduate"],
                "duration": None,
                "compensation": None,
                "publication_date": today_date,
                "deadline": "Not provided by source",
                "url": "https://www.myjobmag.com/jobs/pwc-intern",
                "description": "Accounting internship in Lagos.",
                "requirements": [],
                "preferred_skills": [],
                "source": "MyJobMag",
                "source_type": "Nigerian Job Board",
                "verified": False,
                "discovery_metadata": {"availability_status": "unverified", "source_id": "mjm_1", "original_post_url": "https://www.myjobmag.com/jobs/pwc-intern"},
            }
        ]

    async def fake_arbeitnow():
        return [
            {
                "slug": "berlin-intern",
                "title": "Product Intern",
                "company_name": "EuroTech",
                "description": "Internship in Berlin",
                "url": "https://www.arbeitnow.com/jobs/berlin-intern",
                "tags": ["internship"],
                "job_types": ["Internship"],
                "location": "Berlin, Germany",
                "remote": False,
                "created_at": datetime.now(timezone.utc).timestamp(),
            }
        ]

    monkeypatch.setattr(opportunity_discovery, "_load_employer_records", no_employer)
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", fake_nigeria_free)
    monkeypatch.setattr(opportunity_discovery, "_load_arbeitnow_items", fake_arbeitnow)

    c = TestClient(app)
    opps = c.get("/api/v1/opportunities?include_unverified=true").json()
    assert [o["id"] for o in opps] == ["mjm_1", "arb_berlin-intern"]

    reg = c.post("/api/v1/auth/register", json={
        "email": "ng_tester@savemyit.com",
        "full_name": "Chidi Okonkwo",
        "password": "Password123!",
        "username": "chidi_ng",
    })
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    draft = c.post("/api/v1/applications/from-opportunity/mjm_1", headers=headers)
    assert draft.status_code == 200
    assert draft.json()["organization"] == "PwC Nigeria"
