"""Regression tests for defects found in the engineering audit.

Each test names the behaviour it protects. They exercise the HTTP API end to end
against an isolated SQLite database (see conftest.py).
"""
import io
import json
import uuid
import zipfile
from datetime import date, timedelta
import time

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.models.db_models import DBOpportunity, DBUser, SessionLocal
from app.models.schemas import FullProfile, InternshipPreferences, Opportunity
from app.services import opportunity_discovery
from app.services.matching import MatchingEngine

PASSWORD = "Password123!"


def _client() -> TestClient:
    # A fresh client per user so session cookies never leak between identities.
    return TestClient(app)


def _user(prefix: str = "u") -> tuple[TestClient, dict, str]:
    c = _client()
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@savemyit.com"
    reg = c.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Audit Tester", "password": PASSWORD, "username": f"{prefix}_{suffix}",
    })
    assert reg.status_code == 200, reg.text
    login = c.post("/api/v1/auth/sign-in", json={"email_or_username": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    c.cookies.clear()
    return c, {"Authorization": f"Bearer {login.json()['access_token']}"}, email


def _opportunity(source: str = "Chevron Official Careers", deadline: str = "Not provided by source",
                 preferred_skills: list[str] | None = None, **overrides) -> str:
    opp_id = f"chevron_test_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(DBOpportunity(
            id=opp_id,
            title="Engineering Intern",
            organization="Chevron Nigeria Limited",
            location=overrides.get("location", "Lagos, Nigeria"),
            country="Nigeria",
            industry=overrides.get("industry", "Energy"),
            category="Internship",
            employment_type="Internship",
            deadline=deadline,
            publication_date=date.today().isoformat(),
            url=f"https://careers.chevron.com/job/{opp_id}",
            description="Test fixture only; not a real opportunity.",
            requirements_data="[]",
            preferred_skills_data=json.dumps(preferred_skills or []),
            eligible_levels_data=json.dumps(overrides.get("eligible_levels", [])),
            source=source,
            source_type="Official Employer",
            verified=True,
            status="active",
        ))
        db.commit()
    finally:
        db.close()
    return opp_id


def _complete_and_approve(c: TestClient, h: dict, app_id: str) -> dict:
    completed = c.put(f"/api/v1/applications/{app_id}", headers=h, json={
        "cover_letter": "Dear Hiring Team,\n\nI am applying.\n\nSincerely,\nAudit Tester",
        "answers": [{"question": "Why?", "answer": "My own reason."}],
    })
    assert completed.status_code == 200, completed.text
    approved = c.post(f"/api/v1/approvals/{app_id}/approve", headers=h, json={
        "confirmed": True, "content_hash": completed.json()["content_hash"],
    })
    assert approved.status_code == 200, approved.text
    return approved.json()


def _pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _docx_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<w:document/>")
    return buffer.getvalue()


# ── 1-3. Authentication, account isolation and password reset ─────────────────

def test_protected_endpoints_require_authentication():
    anon = _client()
    for method, path in [
        ("get", "/api/v1/profile"), ("get", "/api/v1/applications"), ("get", "/api/v1/documents"),
        ("get", "/api/v1/matches"), ("post", "/api/v1/approvals/x/submit"),
    ]:
        assert getattr(anon, method)(path).status_code == 401, path


def test_forged_or_unsigned_tokens_are_rejected():
    import jwt
    anon = _client()
    forged = jwt.encode({"sub": "usr_x", "exp": 9999999999}, "not-the-secret", algorithm="HS256")
    assert anon.get("/api/v1/profile", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    unsigned = jwt.encode({"sub": "usr_x"}, "", algorithm="none") if hasattr(jwt, "encode") else "x"
    assert anon.get("/api/v1/profile", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_users_cannot_read_modify_approve_or_submit_another_users_application():
    owner, h_owner, _ = _user("owner")
    attacker, h_attacker, _ = _user("attacker")
    opp_id = _opportunity()
    app_id = owner.post(f"/api/v1/applications/from-opportunity/{opp_id}", headers=h_owner).json()["id"]

    assert attacker.get(f"/api/v1/applications/{app_id}", headers=h_attacker).status_code == 404
    assert attacker.put(f"/api/v1/applications/{app_id}", headers=h_attacker,
                        json={"cover_letter": "hijack"}).status_code == 404
    assert attacker.post(f"/api/v1/approvals/{app_id}/approve", headers=h_attacker,
                         json={"confirmed": True, "content_hash": "0" * 64}).status_code == 404
    assert attacker.post(f"/api/v1/approvals/{app_id}/submit", headers=h_attacker).status_code == 404
    assert attacker.get(f"/api/v1/approvals/{app_id}/records", headers=h_attacker).status_code == 404
    # Owner's draft is untouched.
    assert "hijack" not in owner.get(f"/api/v1/applications/{app_id}", headers=h_owner).json()["cover_letter"]


def test_registration_validates_username_and_password_length():
    c = _client()
    base = {"email": f"v_{uuid.uuid4().hex[:6]}@savemyit.com", "full_name": "Valid Name"}
    assert c.post("/api/v1/auth/register", json={**base, "password": PASSWORD, "username": "a@b.com"}).status_code == 422
    assert c.post("/api/v1/auth/register", json={**base, "password": "x" * 100}).status_code == 422
    assert c.post("/api/v1/auth/register", json={**base, "password": PASSWORD, "full_name": "  "}).status_code == 422


def test_password_reset_token_is_hashed_single_use_and_revokes_sessions():
    c, h, email = _user("reset")
    assert c.get("/api/v1/profile", headers=h).status_code == 200

    res = c.post("/api/v1/auth/password-reset-request", json={"email": email})
    token = res.json()["dev_token"]
    db = SessionLocal()
    try:
        stored = db.query(DBUser).filter(DBUser.email == email).first().password_reset_token
    finally:
        db.close()
    assert stored and token not in stored and stored.startswith("sha256:")

    ok = c.post("/api/v1/auth/password-reset-confirm", json={"token": token, "new_password": "BrandNewPass456!"})
    assert ok.status_code == 200
    # Token cannot be replayed.
    replay = c.post("/api/v1/auth/password-reset-confirm", json={"token": token, "new_password": "Another789!xx"})
    assert replay.status_code == 400
    # Sessions issued before the reset are revoked.
    assert c.get("/api/v1/profile", headers=h).status_code == 401
    assert c.post("/api/v1/auth/sign-in", json={"email_or_username": email, "password": PASSWORD}).status_code == 401
    assert c.post("/api/v1/auth/sign-in",
                  json={"email_or_username": email, "password": "BrandNewPass456!"}).status_code == 200


def test_sign_in_is_rate_limited_per_identifier():
    c = _client()
    body = {"email_or_username": f"nobody_{uuid.uuid4().hex[:6]}@savemyit.com", "password": "wrong-password"}
    codes = [c.post("/api/v1/auth/sign-in", json=body).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_cookie_session_rejects_cross_origin_state_changes():
    c = _client()
    email = f"csrf_{uuid.uuid4().hex[:6]}@savemyit.com"
    c.post("/api/v1/auth/register", json={"email": email, "full_name": "Cookie User", "password": PASSWORD})
    assert c.cookies.get("savemyit_session")
    # Cookie-authenticated write from a foreign origin is refused (CSRF protection).
    res = c.put("/api/v1/profile", json={"headline": "x"}, headers={"Origin": "https://evil.example"})
    assert res.status_code == 403
    assert c.put("/api/v1/profile", json={"headline": "ok"},
                 headers={"Origin": "http://localhost:3000"}).status_code == 200


# ── 4. Profile accuracy and provenance ────────────────────────────────────────

def test_new_profile_has_no_fabricated_identity_or_preferences():
    c, h, _ = _user("fresh")
    profile = c.get("/api/v1/profile", headers=h).json()
    for field in ("nationality", "state_of_residence", "lga_of_residence", "country", "city"):
        assert profile[field] is None, field
    prefs = profile["preferences"]
    assert prefs["preferred_cities"] == [] and prefs["preferred_industries"] == []
    assert prefs["availability_start"] == ""

    opp_id = _opportunity()
    form = c.get(f"/api/v1/applications/prepare-form/{opp_id}", headers=h).json()
    by_name = {f["field_name"]: f for f in form["mapped_fields"]}
    assert by_name["nationality"]["is_missing"] is True
    assert by_name["availability"]["is_missing"] is True
    assert "verified" not in by_name["skills"]["source_provenance"].lower()


def test_personal_details_are_persisted_not_silently_dropped():
    c, h, _ = _user("persist")
    res = c.put("/api/v1/profile", headers=h, json={
        "nationality": "Ghanaian", "state_of_origin": "Ogun State", "lga_of_origin": "Abeokuta South",
        "state_of_residence": "Oyo State", "full_name": "Updated Legal Name",
    })
    assert res.status_code == 200
    profile = c.get("/api/v1/profile", headers=h).json()
    assert profile["nationality"] == "Ghanaian"
    assert profile["state_of_origin"] == "Ogun State"
    assert profile["lga_of_origin"] == "Abeokuta South"
    assert profile["full_name"] == "Updated Legal Name"


def test_clients_cannot_self_verify_records_or_fake_social_analysis():
    c, h, _ = _user("verify")
    res = c.put("/api/v1/profile", headers=h, json={
        "education": [{"id": "e1", "institution": "Uni", "course": "CS", "is_verified": True,
                       "evidence_status": "verified", "provenance": "verified"}],
        "skill_records": [{"id": "s1", "name": "Python", "provenance_status": "verified"}],
        "links": [{"platform": "GitHub", "url": "https://github.com/x", "verified": True}],
        "social_profiles": [{"id": "sp1", "platform": "GitHub", "url": "https://github.com/x",
                             "connection_state": "analysis_complete", "consent_given": True,
                             "insights": [{"id": "i1", "extracted_claim": "Expert"}]}],
    })
    assert res.status_code == 200
    p = res.json()
    assert p["education"][0]["is_verified"] is False
    assert p["education"][0]["evidence_status"] == "self_reported"
    assert p["skill_records"][0]["provenance_status"] == "self_reported"
    assert p["links"][0]["verified"] is False
    assert p["social_profiles"][0]["connection_state"] == "link_added"
    assert p["social_profiles"][0]["consent_given"] is False
    assert p["social_profiles"][0]["insights"] == []

    skill = c.post("/api/v1/profile/skills", headers=h, json={"name": "SQL"}).json()
    upd = c.put(f"/api/v1/profile/skills/{skill['id']}", headers=h, json={"provenance_status": "verified"})
    assert upd.status_code == 422


def test_skill_evidence_must_be_users_own_document():
    owner, h_owner, _ = _user("docowner")
    other, h_other, _ = _user("docthief")
    doc = owner.post("/api/v1/documents/upload", headers=h_owner, data={"document_type": "certificate"},
                     files={"file": ("cert.pdf", _pdf_bytes(), "application/pdf")}).json()
    res = other.post("/api/v1/profile/skills", headers=h_other,
                     json={"name": "Audit", "supporting_evidence_doc_id": doc["id"]})
    assert res.status_code == 422


def test_unsafe_link_schemes_are_rejected():
    c, h, _ = _user("xss")
    assert c.post("/api/v1/profile/social-profiles", headers=h,
                  json={"platform": "GitHub", "url": "javascript:alert(1)"}).status_code == 422
    assert c.post("/api/v1/profile/social-profiles", headers=h,
                  json={"platform": "GitHub", "url": "httpfoo"}).status_code == 422
    assert c.put("/api/v1/profile", headers=h, json={
        "projects": [{"id": "p", "title": "t", "description": "d", "project_url": "javascript:alert(1)"}],
    }).status_code == 422
    assert c.put("/api/v1/auth/account", headers=h, json={"avatar_url": "data:text/html,hi"}).status_code == 422


# ── 5. Document vault ─────────────────────────────────────────────────────────

def test_document_upload_download_isolation_and_delete():
    owner, h, _ = _user("vault")
    other, h_other, _ = _user("snoop")
    up = owner.post("/api/v1/documents/upload", headers=h, data={"document_type": "transcript"},
                    files={"file": ("../../etc/My Transcript.pdf", _pdf_bytes(), "application/pdf")})
    assert up.status_code == 200, up.text
    doc = up.json()
    assert doc["original_filename"] == "My Transcript.pdf"
    assert doc["document_type"] == "transcript"

    dl = owner.get(f"/api/v1/documents/{doc['id']}/download", headers=h)
    assert dl.status_code == 200 and dl.content == _pdf_bytes()
    assert dl.headers["x-content-type-options"] == "nosniff"
    assert other.get(f"/api/v1/documents/{doc['id']}/download", headers=h_other).status_code == 404
    assert other.delete(f"/api/v1/documents/{doc['id']}", headers=h_other).status_code == 404
    assert doc["id"] not in [d["id"] for d in other.get("/api/v1/documents", headers=h_other).json()]

    assert owner.delete(f"/api/v1/documents/{doc['id']}", headers=h).status_code == 200
    assert owner.get(f"/api/v1/documents/{doc['id']}/download", headers=h).status_code == 404


def test_upload_rejects_disguised_or_invalid_files():
    c, h, _ = _user("badfile")
    cases = [
        ("cv.pdf", b"MZ\x90\x00 not a pdf", "cv"),           # executable bytes named .pdf
        ("cv.docx", b"PK\x03\x04" + b"\x00" * 30, "cv"),        # zip header, not a Word document
        ("cv.exe", b"MZ", "cv"),                               # disallowed extension
        ("cv.pdf", _pdf_bytes(), "passport_scan<script>"),     # unknown document type
    ]
    for name, content, doc_type in cases:
        res = c.post("/api/v1/documents/upload", headers=h, data={"document_type": doc_type},
                     files={"file": (name, content, "application/octet-stream")})
        assert res.status_code == 400, (name, res.text)
    ok = c.post("/api/v1/documents/upload", headers=h, data={"document_type": "cv"},
                files={"file": ("cv.docx", _docx_bytes(), "application/octet-stream")})
    assert ok.status_code == 200


def test_parse_cv_returns_422_for_unreadable_pdf_instead_of_500():
    c, h, _ = _user("parse")
    res = c.post("/api/v1/documents/parse-cv", headers=h,
                 files={"file": ("cv.pdf", b"%PDF-1.4 garbage", "application/pdf")})
    assert res.status_code in (200, 422)
    assert res.status_code != 500


# ── 6 & 13. Discovery resilience, caching and expiry ──────────────────────────

def _employer_record(opp_id: str, deadline: str, status: str = "open") -> dict:
    return {
        "id": opp_id, "title": "Graduate Intern", "organization": "Chevron Nigeria Limited",
        "location": "Lagos, Nigeria", "country": "Nigeria", "is_remote": False, "industry": "Energy",
        "category": "Internship", "employment_type": "Intern", "eligible_levels": [], "duration": None,
        "compensation": None, "publication_date": date.today().isoformat(), "deadline": deadline,
        "url": f"https://careers.chevron.com/job/{opp_id}", "description": "Fixture", "requirements": [],
        "preferred_skills": [], "source": "Chevron Official Careers", "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": {"availability_status": status, "source_id": opp_id,
                               "original_post_url": f"https://careers.chevron.com/job/{opp_id}"},
    }


def test_one_source_outage_does_not_hide_other_sources(monkeypatch):
    async def chevron_down(client, **kwargs):
        raise RuntimeError("Chevron unreachable")

    async def evergreen(client):
        rec = _employer_record("shell_ng_siwes", "Not provided by source", "evergreen_program")
        rec["source"] = "Shell Nigeria Official Careers"
        return [rec]

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", chevron_down)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", evergreen)
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)
    res = _client().get("/api/v1/opportunities?strict_recency=false")
    assert res.status_code == 200
    assert [o["id"] for o in res.json()] == ["shell_ng_siwes"]


def test_live_sources_are_cached_and_refreshed_once_under_load(monkeypatch):
    calls = {"chevron": 0}

    async def chevron(client, **kwargs):
        calls["chevron"] += 1
        return [_employer_record("chevron_cache_1", "Not provided by source")]

    async def evergreen(client):
        return []

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", chevron)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", evergreen)
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)
    c = _client()
    for _ in range(3):
        assert c.get("/api/v1/opportunities").status_code == 200
    assert calls["chevron"] == 1


def test_cached_listing_is_reported_closed_once_its_deadline_passes(monkeypatch):
    yesterday = (date.today() - timedelta(days=2)).isoformat()

    async def chevron(client, **kwargs):
        return [_employer_record("chevron_expired_1", yesterday, status="open")]

    async def evergreen(client):
        return []

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", chevron)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", evergreen)
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)
    c = _client()
    assert c.get("/api/v1/opportunities").json() == []
    closed = c.get("/api/v1/opportunities?include_closed=true").json()
    assert closed[0]["discovery_metadata"]["availability_status"] == "closed"


def test_saving_requires_auth_and_is_per_user(monkeypatch):
    opp_id = _opportunity()
    assert _client().put(f"/api/v1/opportunities/{opp_id}/save").status_code == 401
    a, h_a, _ = _user("savera")
    b, h_b, _ = _user("saverb")
    assert a.put(f"/api/v1/opportunities/{opp_id}/save", headers=h_a).json()["status"] == "saved"
    assert b.get(f"/api/v1/opportunities/{opp_id}", headers=h_b).json()["status"] == "active"
    assert a.get(f"/api/v1/opportunities/{opp_id}", headers=h_a).json()["status"] == "saved"
    assert a.put(f"/api/v1/opportunities/{opp_id}/save", headers=h_a).json()["status"] == "active"


# ── 7. Matching ───────────────────────────────────────────────────────────────

def _profile(**kwargs) -> FullProfile:
    return FullProfile(id="p", user_id="u", full_name="T", email="t@x.test", **kwargs)


def _opp(**kwargs) -> Opportunity:
    base = dict(id="o", title="Intern", organization="Org", location="Not specified by source",
                url="https://x.test", description="d")
    return Opportunity(**{**base, **kwargs})


def test_missing_data_is_neutral_not_a_strong_match():
    result = MatchingEngine.calculate_match(_profile(), _opp())
    assert result.overall_match_percentage == 50
    assert result.data_coverage_percentage == 0
    assert all(not f.assessed for f in result.factors)


def test_match_points_sum_to_headline_and_reflect_real_evidence():
    profile = _profile(
        skills=["Python", "SQL"],
        education=[{"id": "e", "institution": "UNILAG", "course": "Computer Science", "degree_type": "BSc"}],
        preferences=InternshipPreferences(preferred_cities=["Lagos"], preferred_industries=["Energy"]),
    )
    strong = MatchingEngine.calculate_match(profile, _opp(
        preferred_skills=["python", "SQL"], eligible_levels=["Undergraduate"], location="Lagos, Nigeria",
        industry="Energy",
    ))
    assert strong.overall_match_percentage == 100
    assert strong.data_coverage_percentage == 100
    assert round(sum(f.points for f in strong.factors)) == strong.overall_match_percentage

    weak = MatchingEngine.calculate_match(profile, _opp(
        preferred_skills=["AutoCAD", "Revit"], eligible_levels=["Higher National Diploma"],
        location="Kano, Nigeria", industry="Construction",
    ))
    assert weak.overall_match_percentage < 30
    assert weak.missing_skills == ["AutoCAD", "Revit"]


# ── 8-12. Application generation, modification, approval and submission ───────

def test_verified_employer_listing_supports_full_application_workflow():
    """Previously only Arbeitnow rows could be matched or used for drafts, so every
    listing the UI offered "Inspect & Auto-Fill" for returned 404."""
    c, h, _ = _user("flow")
    opp_id = _opportunity(source="Chevron Official Careers", preferred_skills=["Python"])
    assert c.get(f"/api/v1/matches/{opp_id}", headers=h).status_code == 200
    assert c.get(f"/api/v1/applications/prepare-form/{opp_id}", headers=h).status_code == 200
    created = c.post(f"/api/v1/applications/from-opportunity/{opp_id}", headers=h)
    assert created.status_code == 200
    # Opening the same opportunity again returns the existing draft instead of duplicating it.
    again = c.post(f"/api/v1/applications/from-opportunity/{opp_id}", headers=h)
    assert again.json()["id"] == created.json()["id"]
    assert len(c.get("/api/v1/applications", headers=h).json()) == 1

    approval = _complete_and_approve(c, h, created.json()["id"])
    assert len(approval["content_hash"]) == 64

    submitted = c.post(f"/api/v1/approvals/{created.json()['id']}/submit", headers=h)
    assert submitted.status_code == 200
    body = submitted.json()
    assert body["delivery"] == "not_transmitted_by_savemyit"
    assert body["submission_method"] == "user_reported_external"
    assert body["external_application_url"].startswith("https://careers.chevron.com/")
    # Already-submitted applications cannot be re-submitted, re-approved or edited.
    assert c.post(f"/api/v1/approvals/{created.json()['id']}/submit", headers=h).status_code == 400
    assert c.put(f"/api/v1/applications/{created.json()['id']}", headers=h,
                 json={"cover_letter": "changed after submission"}).status_code == 400
    # Tracking status after submission is allowed.
    tracked = c.put(f"/api/v1/applications/{created.json()['id']}", headers=h, json={"status": "Interview"})
    assert tracked.status_code == 200 and tracked.json()["status"] == "Interview"


def test_unknown_source_and_closed_listings_cannot_start_applications():
    c, h, _ = _user("closed")
    demo = _opportunity(source="Demo seed")
    assert c.post(f"/api/v1/applications/from-opportunity/{demo}", headers=h).status_code == 404
    past = (date.today() - timedelta(days=3)).isoformat()
    closed = _opportunity(deadline=past)
    res = c.post(f"/api/v1/applications/from-opportunity/{closed}", headers=h)
    assert res.status_code == 400 and "closing date" in res.json()["detail"]


def test_approval_and_submission_status_cannot_be_set_directly():
    c, h, _ = _user("bypass")
    app_id = c.post(f"/api/v1/applications/from-opportunity/{_opportunity()}", headers=h).json()["id"]
    for status in ("Submitted", "Approved"):
        res = c.put(f"/api/v1/applications/{app_id}", headers=h, json={"status": status})
        assert res.status_code == 400, status
    assert c.put(f"/api/v1/applications/{app_id}", headers=h, json={"status": "Interview"}).status_code == 400
    forged = c.put(f"/api/v1/applications/{app_id}", headers=h,
                   json={"checklist": {"user_approval_received": True}})
    assert forged.json()["checklist"]["user_approval_received"] is False
    assert c.put(f"/api/v1/applications/{app_id}", headers=h, json={"is_approved": True}).status_code == 422
    assert c.post(f"/api/v1/approvals/{app_id}/submit", headers=h).status_code == 400


def test_approval_requires_reviewed_hash_and_is_not_duplicated():
    c, h, _ = _user("stale")
    app_id = c.post(f"/api/v1/applications/from-opportunity/{_opportunity()}", headers=h).json()["id"]
    completed = c.put(f"/api/v1/applications/{app_id}", headers=h, json={
        "cover_letter": "Final letter.", "answers": [{"question": "Q", "answer": "A"}],
    }).json()
    # Another tab edits the application after the user loaded it.
    c.put(f"/api/v1/applications/{app_id}", headers=h, json={"cover_letter": "Edited elsewhere."})
    stale = c.post(f"/api/v1/approvals/{app_id}/approve", headers=h,
                   json={"confirmed": True, "content_hash": completed["content_hash"]})
    assert stale.status_code == 409
    assert c.post(f"/api/v1/approvals/{app_id}/approve", headers=h,
                  json={"confirmed": False, "content_hash": completed["content_hash"]}).status_code == 400

    current = c.get(f"/api/v1/applications/{app_id}", headers=h).json()
    for _ in range(2):
        ok = c.post(f"/api/v1/approvals/{app_id}/approve", headers=h,
                    json={"confirmed": True, "content_hash": current["content_hash"]})
        assert ok.status_code == 200
    records = c.get(f"/api/v1/approvals/{app_id}/records", headers=h).json()
    assert len(records) == 1
    assert records[0]["approver_ip"] != "127.0.0.1" or records[0]["approver_ip"] is None


def test_attachment_changes_after_approval_require_reapproval():
    c, h, _ = _user("attach")
    other, h_other, _ = _user("attachother")
    foreign_doc = other.post("/api/v1/documents/upload", headers=h_other, data={"document_type": "cv"},
                             files={"file": ("x.pdf", _pdf_bytes(), "application/pdf")}).json()
    doc = c.post("/api/v1/documents/upload", headers=h, data={"document_type": "cv"},
                 files={"file": ("cv.pdf", _pdf_bytes(), "application/pdf")}).json()
    app_id = c.post(f"/api/v1/applications/from-opportunity/{_opportunity()}", headers=h).json()["id"]

    assert c.put(f"/api/v1/applications/{app_id}", headers=h,
                 json={"attached_document_ids": [foreign_doc["id"]]}).status_code == 400

    attached = c.put(f"/api/v1/applications/{app_id}", headers=h, json={
        "attached_document_ids": [doc["id"]], "cover_letter": "Letter.",
        "answers": [{"question": "Q", "answer": "A"}],
    }).json()
    c.post(f"/api/v1/approvals/{app_id}/approve", headers=h,
           json={"confirmed": True, "content_hash": attached["content_hash"]})

    # Deleting the attached file after approval must block submission.
    assert c.delete(f"/api/v1/documents/{doc['id']}", headers=h).status_code == 200
    blocked = c.post(f"/api/v1/approvals/{app_id}/submit", headers=h)
    assert blocked.status_code == 400 and "modified after approval" in blocked.json()["detail"]
    assert c.get(f"/api/v1/applications/{app_id}", headers=h).json()["is_approved"] is False


def test_hash_covers_all_material_fields():
    from app.models.db_models import DBApplication
    from app.services.approval_service import ApprovalSafetyService

    base = dict(id="a", user_id="u", opportunity_id="o", opportunity_title="t", organization="o",
                cover_letter="c", cv_version="v1", answers_data="[]", attached_document_ids_data="[]", version=1)
    reference = ApprovalSafetyService.calculate_content_hash(DBApplication(**base), [])
    for field, value in [("cover_letter", "c2"), ("cv_version", "v2"), ("opportunity_id", "o2"),
                         ("answers_data", '[{"question":"q","answer":"a"}]'),
                         ("attached_document_ids_data", '["doc_1"]'), ("version", 2)]:
        changed = ApprovalSafetyService.calculate_content_hash(DBApplication(**{**base, field: value}), [])
        assert changed != reference, field


def test_unexpected_errors_do_not_leak_internals(monkeypatch):
    from app.services import application_service

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal path /srv/db password=hunter2")

    monkeypatch.setattr(application_service.ApplicationService, "create_application_from_opportunity", boom)
    c, h, _ = _user("leak")
    res = TestClient(app, raise_server_exceptions=False).post(
        f"/api/v1/applications/from-opportunity/{_opportunity()}", headers=h
    )
    assert res.status_code == 500
    assert "hunter2" not in res.text and "/srv" not in res.text


# ── Finder filters (reported: "No verified employer sources records found") ──

def _finder_sources(monkeypatch, extra_unverified: int = 0):
    async def chevron(client, **kwargs):
        rec = _employer_record("chevron_R1", "Not provided by source")
        rec.update({"location": "Lekki, Lagos, Nigeria", "title": "NMA Undergraduate Internship",
                    "description": "Engineering and geoscience undergraduates on SIWES."})
        return [rec]

    async def evergreen(client):
        rec = _employer_record("shell_ng_siwes", "Not provided by source", "evergreen_program")
        rec.update({"location": "Nigeria", "industry": "Not specified by source",
                    "category": "SIWES / Industrial Training",
                    "source": "Shell Nigeria Official Careers", "publication_date": None})
        return [rec]

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", chevron)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", evergreen)
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)


@pytest.mark.parametrize("location, expected", [
    ("Nigeria", {"chevron_R1", "shell_ng_siwes"}),
    ("Lagos State", {"chevron_R1", "shell_ng_siwes"}),   # state name never appears verbatim
    ("Lekki", {"chevron_R1", "shell_ng_siwes"}),
    ("Ogun State", {"shell_ng_siwes"}),                   # nationwide programme still applies
    ("Germany", set()),
])
def test_location_filter_understands_states_and_nationwide_programmes(monkeypatch, location, expected):
    _finder_sources(monkeypatch)
    res = _client().get("/api/v1/opportunities", params={"location": location})
    assert {o["id"] for o in res.json()} == expected


@pytest.mark.parametrize("discipline, expected", [
    ("Engineering: Civil, Mechanical, Electrical, Chemical and Agricultural", {"chevron_R1", "shell_ng_siwes"}),
    ("Law", {"shell_ng_siwes"}),  # SIWES programme is discipline-neutral; the engineering vacancy is not law
])
def test_discipline_filter_matches_keywords_not_the_whole_label(monkeypatch, discipline, expected):
    _finder_sources(monkeypatch)
    res = _client().get("/api/v1/opportunities", params={"industry": discipline})
    assert {o["id"] for o in res.json()} == expected


def test_all_records_view_keeps_verified_listings_first(monkeypatch):
    _finder_sources(monkeypatch)

    async def arbeitnow():
        return [{
            "slug": f"intern-{i}", "title": f"Marketing Intern {i}", "company_name": "Board Co",
            "description": "internship", "url": f"https://www.arbeitnow.com/jobs/intern-{i}",
            "tags": [], "job_types": [], "location": "Berlin", "remote": False,
            "created_at": int(time.time()),
        } for i in range(80)]

    monkeypatch.setattr(opportunity_discovery, "_load_arbeitnow_items", arbeitnow)
    ids = [o["id"] for o in _client().get("/api/v1/opportunities", params={"include_unverified": "true"}).json()]
    assert ids[:2] == ["chevron_R1", "shell_ng_siwes"]


def _portal_and_vacancy_sources(monkeypatch):
    async def chevron(client, **kwargs):
        intern = _employer_record("chevron_intern", "Not provided by source")
        intern.update({"title": "Software Engineering Internship", "category": "Internship"})
        staff = _employer_record("chevron_staff", "Not provided by source")
        staff.update({"title": "Senior Reservoir Engineer", "category": "Opportunity"})
        return [intern, staff]

    async def evergreen(client):
        portal = _employer_record("mtn_ng_careers", "Not provided by source", "evergreen_portal")
        portal.update({"category": "Career portal", "location": "Nigeria", "publication_date": None})
        return [portal]

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", chevron)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", evergreen)
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)


def test_multi_word_search_matches_words_in_any_order(monkeypatch):
    _portal_and_vacancy_sources(monkeypatch)
    c = _client()
    for query in ("software intern", "intern software", "SOFTWARE  internship"):
        ids = {o["id"] for o in c.get("/api/v1/opportunities", params={"query": query}).json()}
        assert ids == {"chevron_intern"}, query
    assert c.get("/api/v1/opportunities", params={"query": "software reservoir"}).json() == []


def test_undergraduate_switch_controls_employer_sources(monkeypatch):
    _portal_and_vacancy_sources(monkeypatch)
    c = _client()
    on = {o["id"] for o in c.get("/api/v1/opportunities", params={"undergraduate_only": "true"}).json()}
    off = {o["id"] for o in c.get("/api/v1/opportunities", params={"undergraduate_only": "false"}).json()}
    assert on == {"chevron_intern"}
    assert off == {"chevron_intern", "chevron_staff", "mtn_ng_careers"}


def test_job_board_remote_posts_and_boilerplate_do_not_bypass_filters(monkeypatch):
    async def none(client, **kwargs):
        return []

    async def arbeitnow():
        return [{
            "slug": "sales-exec", "title": "Account Executive Internship", "company_name": "SaaS Co",
            "description": "Sales internship. We comply with applicable law and regulations.",
            "url": "https://www.arbeitnow.com/jobs/sales-exec", "tags": ["sales"], "job_types": [],
            "location": "Berlin", "remote": True, "created_at": int(time.time()),
        }]

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", none)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", lambda client: none(client))
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)
    monkeypatch.setattr(opportunity_discovery, "_load_arbeitnow_items", arbeitnow)
    c = _client()
    get = lambda **p: [o["id"] for o in c.get("/api/v1/opportunities", params={"include_unverified": "true", **p}).json()]
    assert get() == ["arb_sales-exec"]
    assert get(location="Ogun State") == []          # remote, but no stated Nigeria eligibility
    assert get(location="Remote") == ["arb_sales-exec"]
    assert get(industry="Law") == []                 # "law" only appears in boilerplate


def test_job_board_internship_detection_and_html_descriptions(monkeypatch):
    async def none(client, **kwargs):
        return []

    def post(slug, title, description, tags=()):
        return {"slug": slug, "title": title, "company_name": "Co", "description": description,
                "url": f"https://www.arbeitnow.com/jobs/{slug}", "tags": list(tags), "job_types": [],
                "location": "Lagos", "remote": False, "created_at": int(time.time())}

    async def arbeitnow():
        return [
            post("intl", "International Sales Manager", "Grow our internal and international teams."),
            post("intern", "Software Engineering Intern",
                 "&lt;p&gt;&lt;strong&gt;Join us&lt;/strong&gt;&amp;nbsp;in Lagos.&lt;/p&gt;"),
        ]

    async def no_nigeria():
        return []

    monkeypatch.setattr(opportunity_discovery, "fetch_chevron_listings", none)
    monkeypatch.setattr(opportunity_discovery, "fetch_evergreen_employer_pages", lambda client: none(client))
    monkeypatch.setattr(opportunity_discovery, "_load_nigeria_free_sources", no_nigeria)
    monkeypatch.setattr(opportunity_discovery, "_load_arbeitnow_items", arbeitnow)
    res = _client().get("/api/v1/opportunities", params={"include_unverified": "true"}).json()
    assert [o["id"] for o in res] == ["arb_intern"]          # "international/internal" is not an internship
    assert res[0]["description"] == "Join us in Lagos."       # double-escaped HTML rendered as plain text


# ── Application form autofill ─────────────────────────────────────────────────

def test_form_field_types_match_the_form_definition():
    from app.services.form_prep_service import FORM_FIELD_TYPES, FormPreparationService
    fields = FormPreparationService.prepare_application_form(_profile(), _opp()).mapped_fields
    assert {f.field_name: f.input_type for f in fields} == FORM_FIELD_TYPES


def test_autofill_maps_saved_profile_and_reports_missing_fields():
    c, h, email = _user("autofill")
    c.put("/api/v1/profile", headers=h, json={
        "phone": "+234 801 234 5678", "nationality": "Nigerian",
        "education": [{"id": "e1", "institution": "University of Lagos", "course": "Computer Science",
                       "department": "Computer Science", "level": "300 Level", "graduation_year": "2027"}],
        "skills": ["Python", "SQL"],
        "experience": [{"id": "x1", "organization": "Acme Labs", "role": "Data Intern", "start_date": "2025-06"}],
        "links": [{"platform": "LinkedIn", "url": "https://linkedin.com/in/autofill"}],
    })
    app_id = c.post(f"/api/v1/applications/from-opportunity/{_opportunity()}", headers=h).json()["id"]
    res = c.get(f"/api/v1/applications/{app_id}/form-autofill", headers=h)
    assert res.status_code == 200
    by = {f["field_name"]: f for f in res.json()["mapped_fields"]}
    assert by["email"]["prefilled_value"] == email and by["email"]["input_type"] == "email"
    assert by["institution"]["prefilled_value"] == "University of Lagos"
    assert by["current_level"]["prefilled_value"] == "300 Level"
    assert by["graduation_year"]["prefilled_value"] == "2027"
    assert by["skills"]["prefilled_value"] == "Python, SQL"
    assert by["experience"]["prefilled_value"].startswith("Data Intern at Acme Labs")
    assert by["linkedin_url"]["prefilled_value"] == "https://linkedin.com/in/autofill"
    # Nothing is invented for information the user never saved.
    assert by["availability"]["prefilled_value"] == "" and by["availability"]["is_missing"] is True
    assert by["cgpa"]["prefilled_value"] == ""
    # Another user cannot read this application's autofill data.
    other, h2, _ = _user("autofillother")
    assert other.get(f"/api/v1/applications/{app_id}/form-autofill", headers=h2).status_code == 404


def test_form_fields_are_validated_persisted_and_covered_by_approval():
    c, h, _ = _user("formsave")
    app_id = c.post(f"/api/v1/applications/from-opportunity/{_opportunity()}", headers=h).json()["id"]
    bad = c.put(f"/api/v1/applications/{app_id}", headers=h,
                json={"form_fields": {"email": "not-an-email", "graduation_year": "27"}})
    assert bad.status_code == 400 and "Email" in bad.json()["detail"]
    assert c.put(f"/api/v1/applications/{app_id}", headers=h,
                 json={"form_fields": {"made_up_field": "x"}}).status_code == 400

    saved = c.put(f"/api/v1/applications/{app_id}", headers=h, json={
        "form_fields": {"full_name": "Ada Obi", "email": "ada@example.com", "cgpa": ""},
        "cover_letter": "Final letter.", "answers": [{"question": "Q", "answer": "A"}],
    }).json()
    assert saved["form_fields"] == {"full_name": "Ada Obi", "email": "ada@example.com"}  # blanks dropped
    assert c.get(f"/api/v1/applications/{app_id}", headers=h).json()["form_fields"]["full_name"] == "Ada Obi"

    c.post(f"/api/v1/approvals/{app_id}/approve", headers=h,
           json={"confirmed": True, "content_hash": saved["content_hash"]})
    edited = c.put(f"/api/v1/applications/{app_id}", headers=h,
                   json={"form_fields": {"full_name": "Ada Obi", "email": "ada.obi@example.com"}}).json()
    assert edited["is_approved"] is False                     # editing the form needs re-approval
    assert edited["content_hash"] != saved["content_hash"]
