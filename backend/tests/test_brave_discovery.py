import asyncio
import json
from datetime import date
from types import SimpleNamespace

from app.services import brave_discovery


def _posting(**overrides):
    posting = {
        "@type": "JobPosting",
        "title": "Undergraduate Software Engineering Intern",
        "datePosted": "2026-11-10",
        "description": "Internship for undergraduate students.",
        "employmentType": "INTERN",
        "identifier": {"value": "role-123"},
        "url": "https://jobs.lever.co/acme/role-123",
        "hiringOrganization": {"name": "Acme Nigeria"},
        "jobLocation": [{"address": {"addressCountry": "Nigeria", "addressLocality": "Lagos"}}],
        "validThrough": "2026-12-15",
    }
    posting.update(overrides)
    return posting


def test_brave_results_are_verified_at_allowlisted_employer_ats(monkeypatch):
    monkeypatch.setenv("BRAVE_SEARCH_ENABLED", "true")
    posting = _posting()
    html = f'<script type="application/ld+json">{json.dumps(posting)}</script>'
    result_url = posting["url"]

    class FakeClient:
        async def get(self, url, **kwargs):
            if url == brave_discovery.BRAVE_SEARCH_URL:
                assert kwargs["headers"]["X-Subscription-Token"] == "test-key"
                assert kwargs["params"]["country"] == "NG"
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: {"web": {"results": [{"url": result_url, "title": posting["title"]}]}},
                )
            return SimpleNamespace(
                text=html, url=result_url, raise_for_status=lambda: None,
            )

    brave_discovery._cache_expires_at = 0
    records = asyncio.run(brave_discovery.fetch_brave_verified_listings(
        FakeClient(), api_key="test-key", today=date(2026, 11, 25),
    ))

    assert len(records) == 1
    record = records[0]
    assert record["verified"] is True
    assert record["organization"] == "Acme Nigeria"
    assert record["publication_date"] == "2026-11-10"
    assert record["discovery_metadata"]["availability_status"] == "open"
    assert record["discovery_metadata"]["discovered_via"] == "Brave Search API"


def test_brave_discovery_rejects_untrusted_hosts_and_non_nigeria_jobs():
    today = date(2026, 11, 25)
    base = {"url": "https://jobs.lever.co/acme/role-123"}

    assert brave_discovery._make_record(
        {"url": "https://scam.example/role"}, _posting(url="https://scam.example/role"), today
    ) is None
    assert brave_discovery._make_record(
        base, _posting(jobLocation=[{"address": {"addressCountry": "United States"}}]), today
    ) is None
    assert brave_discovery._make_record(
        base,
        _posting(
            title="Senior Engineering Manager",
            employmentType="FULL_TIME",
            description="Manages a team of interns.",
        ),
        today,
    ) is None


def test_brave_discovery_drops_stale_records(monkeypatch):
    monkeypatch.setenv("BRAVE_SEARCH_ENABLED", "true")
    posting = _posting(datePosted="2026-01-01")
    html = f'<script type="application/ld+json">{json.dumps(posting)}</script>'
    result_url = posting["url"]

    class FakeClient:
        async def get(self, url, **_kwargs):
            if url == brave_discovery.BRAVE_SEARCH_URL:
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: {"web": {"results": [{"url": result_url}]}},
                )
            return SimpleNamespace(text=html, url=result_url, raise_for_status=lambda: None)

    brave_discovery._cache_expires_at = 0
    records = asyncio.run(brave_discovery.fetch_brave_verified_listings(
        FakeClient(), api_key="test-key", today=date(2026, 11, 25),
    ))
    assert records == []


def test_brave_search_is_noop_without_a_server_side_key(monkeypatch):
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)
    monkeypatch.setenv("BRAVE_SEARCH_ENABLED", "true")

    class NoCalls:
        async def get(self, *_args, **_kwargs):
            raise AssertionError("Brave must not be called without a key")

    assert asyncio.run(brave_discovery.fetch_brave_verified_listings(NoCalls())) == []


def test_brave_results_are_cached_for_subsequent_finder_requests(monkeypatch):
    monkeypatch.setenv("BRAVE_SEARCH_ENABLED", "true")
    posting = _posting()
    url = posting["url"]
    html = f'<script type="application/ld+json">{json.dumps(posting)}</script>'

    class FakeClient:
        search_calls = 0

        async def get(self, request_url, **_kwargs):
            if request_url == brave_discovery.BRAVE_SEARCH_URL:
                self.search_calls += 1
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: {"web": {"results": [{"url": url}]}},
                )
            return SimpleNamespace(text=html, url=url, raise_for_status=lambda: None)

    brave_discovery._cache_expires_at = 0
    client = FakeClient()
    first = asyncio.run(brave_discovery.fetch_brave_verified_listings(client, api_key="test-key", today=date(2026, 11, 25)))
    second = asyncio.run(brave_discovery.fetch_brave_verified_listings(client, api_key="test-key", today=date(2026, 11, 25)))
    assert first == second
    assert client.search_calls == 1
