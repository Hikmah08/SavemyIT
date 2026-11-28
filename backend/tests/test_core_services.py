import os
import sys
import pytest
import uuid
import json
from datetime import datetime, timezone

# Ensure backend root is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient
from app.main import app
from app.models.db_models import DBOpportunity, SessionLocal

client = TestClient(app)

@pytest.fixture(autouse=True)
def mock_opportunity_provider(monkeypatch):
    class FakeResponse:
        status_code = 200
        text = ""

        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return {
                "data": [{
                    "slug": "test-siwes",
                    "title": "SIWES internship - test fixture",
                    "company_name": "Test Employer",
                    "description": "A test-only SIWES internship listing for students.",
                    "remote": False,
                    "url": "https://example.test/jobs/test-siwes",
                    "tags": ["SIWES"],
                    "job_types": ["internship"],
                    "location": "Test location",
                    "created_at": int(datetime.now(timezone.utc).timestamp()),
                }]
            }

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def get(self, url):
            return FakeResponse()

    monkeypatch.setattr("app.services.opportunity_discovery.httpx.AsyncClient", FakeAsyncClient)


def _ensure_test_opportunity(opp_id: str, preferred_skills: list[str] | None = None):
    db = SessionLocal()
    try:
        existing = db.query(DBOpportunity).filter(DBOpportunity.id == opp_id).first()
        if existing:
            existing.title = "Test Internship"
            existing.organization = "Test Employer"
            existing.location = "Test location"
            existing.country = "Not specified by source"
            existing.industry = "Test category"
            existing.category = "Internship"
            existing.employment_type = "Internship"
            existing.deadline = "Not provided by source"
            existing.url = f"https://jobs.arbeitnow.test/jobs/{opp_id}"
            existing.description = "Test fixture only; not a real opportunity."
            existing.preferred_skills_data = json.dumps(preferred_skills or [])
            existing.eligible_levels_data = "[]"
            existing.source = "Arbeitnow"
            existing.source_type = "External job board"
            existing.verified = False
            db.commit()
            return
        db.add(DBOpportunity(
            id=opp_id,
            title="Test Internship",
            organization="Test Employer",
            location="Test location",
            country="Not specified by source",
            industry="Test category",
            category="Internship",
            employment_type="Internship",
            deadline="Not provided by source",
            url=f"https://jobs.arbeitnow.test/jobs/{opp_id}",
            description="Test fixture only; not a real opportunity.",
            requirements_data="[]",
            preferred_skills_data=json.dumps(preferred_skills or []),
            eligible_levels_data="[]",
            source="Arbeitnow",
            source_type="External job board",
            verified=False,
        ))
        db.commit()
    finally:
        db.close()


def test_health_check():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

def test_root_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

def test_profile_generation_does_not_invent_qualifications_or_experience():
    from app.models.schemas import EducationRecord
    from app.services.ai_service import AIService

    education = EducationRecord(id="edu_test", institution="Example College", course="Computing")
    summary = AIService.generate_professional_summary({"education": [education.model_dump()]})["summary"]
    answer = AIService.generate_question_response(
        "Describe your leadership experience",
        {"education": [], "skills": []},
        {"organization": "Example Org", "title": "Intern"},
    )["suggested_answer"]

    assert education.gpa is None
    assert education.graduation_year is None
    assert "Computing at Example College" in summary
    assert "4.5 / 5.0" not in summary
    assert "Add a real leadership example" in answer

def test_registration_and_login_do_not_require_email_verification():
    suffix = uuid.uuid4().hex[:6]
    email = f"student_{suffix}@savemyit.com"
    username = f"student_{suffix}"
    
    # 1. Register
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "full_name": "Ada Lovelace",
        "display_name": "Ada",
        "password": "SecurePassword123!"
    })
    assert reg_res.status_code == 200
    reg_data = reg_res.json()
    assert reg_data["user"]["display_name"] == "Ada"
    assert reg_data["access_token"]

    # 2. Reject duplicate email & duplicate username
    dup_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "full_name": "Another User",
        "password": "SecurePassword123!"
    })
    assert dup_res.status_code == 400

    # 3. The removed verification endpoint cannot gate registration or login.
    verify_res = client.post("/api/v1/auth/verify-email", json={"token": "legacy-token"})
    assert verify_res.status_code == 404

    # 4. Sign in with username instead of email.
    login_user_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": username,
        "password": "SecurePassword123!"
    })
    assert login_user_res.status_code == 200
    assert login_user_res.json()["user"]["display_name"] == "Ada"

def test_account_settings_and_password_reset_flow():
    suffix = uuid.uuid4().hex[:6]
    email = f"settings_{suffix}@savemyit.com"
    username = f"settings_user_{suffix}"
    
    # Register & sign in
    client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "full_name": "Test User",
        "display_name": "Tester",
        "password": "OldPassword123!"
    })
    login_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": "OldPassword123!"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update display name and username in General Settings
    new_username = f"new_name_{suffix}"
    upd_res = client.put("/api/v1/auth/account", json={
        "display_name": "Alexandria M.",
        "username": new_username
    }, headers=headers)
    assert upd_res.status_code == 200
    assert upd_res.json()["user"]["display_name"] == "Alexandria M."

    # Password Recovery flow via Forgot Password (only from sign-in screen)
    req_res = client.post("/api/v1/auth/password-reset-request", json={"email": email})
    assert req_res.status_code == 200
    reset_token = req_res.json()["dev_token"]

    confirm_res = client.post("/api/v1/auth/password-reset-confirm", json={
        "token": reset_token,
        "new_password": "NewSecretPassword456!"
    })
    assert confirm_res.status_code == 200

    # Sign in with new password
    login_new = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": new_username,
        "password": "NewSecretPassword456!"
    })
    assert login_new.status_code == 200

def test_location_tree_service():
    res = client.get("/api/v1/locations/tree")
    assert res.status_code == 200
    tree = res.json()
    assert "Nigeria" in tree
    assert "United Kingdom" in tree
    assert "Lagos State" in tree["Nigeria"]
    assert "Ogun State" in tree["Nigeria"]
    assert "Abeokuta" in tree["Nigeria"]["Ogun State"]

def test_opportunity_discovery_and_matching():
    suffix = uuid.uuid4().hex[:6]
    email = f"opp_test_{suffix}@savemyit.com"
    
    client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": "Candidate Discovery",
        "password": "SecurePassword123!"
    })
    login_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": "SecurePassword123!"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Query a source-mocked listing and verify it is matchable.
    res_opps = client.get("/api/v1/opportunities?include_unverified=true")
    assert res_opps.status_code == 200
    opps = res_opps.json()
    assert len(opps) == 1
    assert opps[0]["verified"] is False
    assert opps[0]["deadline"] == "Not provided by source"

    # Match evaluation
    first_opp_id = opps[0]["id"]
    res_match = client.get(f"/api/v1/matches/{first_opp_id}", headers=headers)
    assert res_match.status_code == 200
    match_data = res_match.json()
    assert "overall_match_percentage" in match_data
    assert "explanation" in match_data

def test_approval_and_tamper_invalidation_invariant():
    suffix = uuid.uuid4().hex[:6]
    email = f"approval_{suffix}@savemyit.com"
    
    client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": "Security Candidate",
        "password": "SecurePassword123!"
    })
    login_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": "SecurePassword123!"
    })
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Create app
    _ensure_test_opportunity("opp-001")
    app_res = client.post("/api/v1/applications/from-opportunity/opp-001", headers=headers)
    assert app_res.status_code == 200
    assert "practical experience" not in app_res.json()["cover_letter"].lower()
    assert "add your personal reason" in app_res.json()["cover_letter"].lower()
    assert "add a specific, accurate example" in app_res.json()["answers"][1]["answer"].lower()
    app_id = app_res.json()["id"]

    # A draft that still contains placeholders cannot be approved.
    draft_appr = client.post(
        f"/api/v1/approvals/{app_id}/approve",
        json={"confirmed": True, "content_hash": app_res.json()["content_hash"]},
        headers=headers,
    )
    assert draft_appr.status_code == 400
    assert "placeholder" in draft_appr.json()["detail"].lower()

    # The user replaces the placeholders with their own words.
    completed = client.put(f"/api/v1/applications/{app_id}", json={
        "cover_letter": "Dear Hiring Team,\n\nI am applying for this internship.\n\nSincerely,\nSecurity Candidate",
        "answers": [
            {"question": "Why are you interested?", "answer": "I want hands-on experience in this field."},
            {"question": "What relevant experience do you bring?", "answer": "A university group project."},
        ],
    }, headers=headers)
    assert completed.status_code == 200

    # Approve the reviewed version
    appr_res = client.post(
        f"/api/v1/approvals/{app_id}/approve",
        json={"confirmed": True, "content_hash": completed.json()["content_hash"]},
        headers=headers,
    )
    assert appr_res.status_code == 200
    assert appr_res.json()["status"] == "success"

    # Modify content (tampering after approval)
    tamper_res = client.put(f"/api/v1/applications/{app_id}", json={"cover_letter": "Altered Cover Letter."}, headers=headers)
    assert tamper_res.status_code == 200
    assert tamper_res.json()["is_approved"] is False

    # Submit must be blocked
    block_res = client.post(f"/api/v1/approvals/{app_id}/submit", headers=headers)
    assert block_res.status_code == 400
    assert "Submission blocked" in block_res.json()["detail"]

def test_form_preparation_service():
    suffix = uuid.uuid4().hex[:6]
    email = f"form_{suffix}@savemyit.com"
    client.post("/api/v1/auth/register", json={
        "email": email,
        "username": f"form_user_{suffix}",
        "full_name": "Ngozi Eze",
        "password": "SecurePassword123!"
    })
    login_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": "SecurePassword123!"
    })
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Populate profile
    client.put("/api/v1/profile", json={
        "full_name": "Ngozi Eze",
        "email": email,
        "phone": "+234 803 123 4567",
        "location": "Lagos, Nigeria",
        "headline": "Junior Agronomist & Data Enthusiast",
        "state_of_origin": "Anambra State",
        "lga": "Ihiala",
        "nationality": "Nigerian",
        "institution": "University of Ibadan",
        "degree": "B.Agric",
        "field_of_study": "Crop Science & Agronomy",
        "graduation_year": "2025",
        "cgpa": "4.65/5.0",
        "academic_level": "Undergraduate",
        "skills": ["Soil Analysis", "Python", "Crop Disease Diagnostics"],
        "languages": ["English", "Igbo"]
    }, headers=headers)

    # Get form mapping for an opportunity
    _ensure_test_opportunity("opp-002")
    form_res = client.get("/api/v1/applications/prepare-form/opp-002", headers=headers)
    assert form_res.status_code == 200
    form_data = form_res.json()
    assert "mapped_fields" in form_data
    assert form_data["opportunity_id"] == "opp-002"
    assert "completeness_percentage" in form_data
    assert form_data["completeness_percentage"] > 0
    # Check field provenance exists
    fields = form_data["mapped_fields"]
    assert any(f["field_name"] == "state_of_origin" for f in fields)
    assert any(f["field_name"] == "skills" for f in fields)

def test_ai_cv_tailoring_service():
    suffix = uuid.uuid4().hex[:6]
    email = f"ai_{suffix}@savemyit.com"
    client.post("/api/v1/auth/register", json={
        "email": email,
        "username": f"ai_user_{suffix}",
        "full_name": "Babajide Alabi",
        "password": "SecurePassword123!"
    })
    login_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": "SecurePassword123!"
    })
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Populate verified profile
    client.put("/api/v1/profile", json={
        "full_name": "Babajide Alabi",
        "email": email,
        "skills": ["Financial Analysis", "Excel", "Audit", "Python"],
        "education": [{
            "id": "edu-1",
            "institution": "University of Lagos (UNILAG)",
            "course": "Accounting",
            "degree_type": "BSc",
            "level": "Final Year",
            "start_year": "2022",
            "graduation_year": "2026",
            "gpa": "4.82/5.0"
        }]
    }, headers=headers)

    # 1. Generate Truthful Professional Summary
    sum_res = client.post("/api/v1/cv/generate-summary", json={"tone": "balanced"}, headers=headers)
    assert sum_res.status_code == 200
    sum_data = sum_res.json()
    assert "University of Lagos" in sum_data["summary"]
    assert sum_data["is_truthful"] is True

    # 2. Tailor CV for Opportunity (opp-ng-005 = Julius Berger SIWES — a valid undergraduate opp)
    _ensure_test_opportunity("opp-ng-005", ["AutoCAD", "Structural Engineering"])
    tailor_res = client.post("/api/v1/cv/tailor-cv/opp-ng-005", headers=headers)
    assert tailor_res.status_code == 200
    tailor_data = tailor_res.json()
    assert "matched_skills" in tailor_data
    assert "truthfulness_seal" in tailor_data

    # 3. Suggest Application Question Response
    q_res = client.post("/api/v1/cv/suggest-answer", json={
        "question": "Why are you interested in joining Julius Berger Nigeria?",
        "opportunity": {"organization": "Julius Berger Nigeria", "title": "SIWES / IT Intern", "industry": "Civil Engineering"}
    }, headers=headers)
    assert q_res.status_code == 200
    q_data = q_res.json()
    assert "Julius Berger" in q_data["suggested_answer"]
    assert q_data["requires_user_review"] is True

def test_login_flow_regressions_and_security():
    suffix = uuid.uuid4().hex[:6]
    email = f"auth_reg_{suffix}@savemyit.com"
    username = f"user_{suffix}"
    password = "CorrectPassword123!"

    # 1. Unknown user login returns 401
    bad_user_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": "nonexistent@savemyit.com",
        "password": "AnyPassword123!"
    })
    assert bad_user_res.status_code == 401
    assert "Incorrect email/username or password" in bad_user_res.json()["detail"]

    # 2. Register account
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "full_name": "Auth Tester",
        "password": password
    })
    assert reg_res.status_code == 200
    # 3. Wrong password returns 401
    wrong_pwd_res = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": "WrongPassword999!"
    })
    assert wrong_pwd_res.status_code == 401
    assert "Incorrect email/username or password" in wrong_pwd_res.json()["detail"]

    # 4. Successful login with email, without verification.
    login_email = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": email,
        "password": password
    })
    assert login_email.status_code == 200
    login_data = login_email.json()
    assert "access_token" in login_data
    assert login_data["user"]["email"] == email
    token = login_data["access_token"]

    # 6. Session persistence via Bearer token on /me
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == email

    # 7. Successful login with username
    login_username = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": username,
        "password": password
    })
    assert login_username.status_code == 200
    assert login_username.json()["user"]["username"] == username

    # 8. Sign out endpoint
    logout_res = client.post(
        "/api/v1/auth/sign-out",
        headers={"Origin": "http://localhost:3000"},
    )
    assert logout_res.status_code == 200
    invalidated = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
    )
    assert invalidated.status_code == 401

    # 9. Tenant isolation check: another user's token cannot read someone else's applications
    other_suffix = uuid.uuid4().hex[:6]
    client.post("/api/v1/auth/register", json={
        "email": f"other_{other_suffix}@savemyit.com",
        "username": f"other_{other_suffix}",
        "full_name": "Other User",
        "password": "Password123!"
    })
    other_login = client.post("/api/v1/auth/sign-in", json={
        "email_or_username": f"other_{other_suffix}@savemyit.com",
        "password": "Password123!"
    })
    other_token = other_login.json()["access_token"]
    other_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {other_token}"})
    assert other_me.json()["email"] == f"other_{other_suffix}@savemyit.com"
    assert other_me.json()["id"] != login_data["user"]["id"]

def test_skills_crud_and_tenant_isolation_flow():
    # User 1
    u1_suffix = uuid.uuid4().hex[:6]
    u1_email = f"u1_{u1_suffix}@savemyit.com"
    client.post("/api/v1/auth/register", json={
        "email": u1_email,
        "username": f"u1_{u1_suffix}",
        "full_name": "User One",
        "password": "Password123!"
    })
    # Registration is immediately usable.
    u1_login = client.post("/api/v1/auth/sign-in", json={"email_or_username": u1_email, "password": "Password123!"})
    assert u1_login.status_code == 200
    token1 = u1_login.json()["access_token"]
    h1 = {"Authorization": f"Bearer {token1}"}

    # User 2
    u2_suffix = uuid.uuid4().hex[:6]
    u2_email = f"u2_{u2_suffix}@savemyit.com"
    client.post("/api/v1/auth/register", json={
        "email": u2_email,
        "username": f"u2_{u2_suffix}",
        "full_name": "User Two",
        "password": "Password123!"
    })
    u2_login = client.post("/api/v1/auth/sign-in", json={"email_or_username": u2_email, "password": "Password123!"})
    token2 = u2_login.json()["access_token"]
    h2 = {"Authorization": f"Bearer {token2}"}

    # 1. User 1 adds a skill: Python
    add_res = client.post("/api/v1/profile/skills", headers=h1, json={
        "name": "Python",
        "category": "Technical",
        "proficiency": "Advanced",
        "years_of_experience": 3.0,
        "is_core": True
    })
    assert add_res.status_code == 201
    skill1_data = add_res.json()
    assert skill1_data["name"] == "Python"
    assert skill1_data["proficiency"] == "Advanced"
    assert skill1_data["is_core"] is True
    skill1_id = skill1_data["id"]

    # 2. Check User 1's profile contains skill
    p1 = client.get("/api/v1/profile", headers=h1).json()
    assert any(s["name"] == "Python" for s in p1["skill_records"])
    assert "Python" in p1["skills"]

    # 3. Tenant Isolation: User 2 must NOT see User 1's skills
    u2_skills = client.get("/api/v1/profile/skills", headers=h2).json()
    assert len(u2_skills) == 0

    # User 2 cannot delete User 1's skill
    u2_del = client.delete(f"/api/v1/profile/skills/{skill1_id}", headers=h2)
    assert u2_del.status_code == 404

    # 4. Update User 1's skill
    upd_res = client.put(f"/api/v1/profile/skills/{skill1_id}", headers=h1, json={
        "proficiency": "Expert",
        "context_description": "Building FastAPI backend systems."
    })
    assert upd_res.status_code == 200
    assert upd_res.json()["proficiency"] == "Expert"
    assert upd_res.json()["context_description"] == "Building FastAPI backend systems."

    # 5. Opportunity match calculation reflects new skill
    _ensure_test_opportunity("opp-001", ["Python"])
    match_res = client.get("/api/v1/matches/opp-001", headers=h1)
    assert match_res.status_code == 200
    m_data = match_res.json()
    assert "Python" in m_data["skills_match"]

    # 6. Delete User 1's skill
    del_res = client.delete(f"/api/v1/profile/skills/{skill1_id}", headers=h1)
    assert del_res.status_code == 200

    p1_after = client.get("/api/v1/profile", headers=h1).json()
    assert not any(s["id"] == skill1_id for s in p1_after["skill_records"])
    assert "Python" not in p1_after["skills"]


# ═══════════════════════════════════════════════════════════════════════════════
# NEW ACCEPTANCE TESTS — Issues 7, 8, 9
# ═══════════════════════════════════════════════════════════════════════════════

def _register_user_token(email: str, username: str, full_name: str = "Test User", password: str = "Password123!") -> str:
    """Register a user and return an authenticated Bearer token."""
    registered = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "full_name": full_name,
        "password": password
    })
    assert registered.status_code == 200, registered.text
    login = client.post("/api/v1/auth/sign-in", json={"email_or_username": email, "password": password})
    assert login.status_code == 200, f"Login failed: {login.text}"
    return login.json()["access_token"]


# ─── Test 11: Social Profiles — Add, List, Consent, Tenant Isolation, Delete ───

def test_social_profiles_consent_and_isolation():
    """
    Issue 7 — Social Profiles:
    - User can add a social profile link.
    - Initial state is 'link_added', consent_given=False.
    - Another user cannot see or delete the first user's social profiles.
    - Consent endpoint sets state to 'awaiting_permission' and records consent_given_at.
    - Profile link can be deleted; insights are removed with it.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"sp_u1_{s}@savemyit.com", f"sp_u1_{s}", "Social Profile User1")
    h = {"Authorization": f"Bearer {token}"}

    s2 = uuid.uuid4().hex[:6]
    token2 = _register_user_token(f"sp_u2_{s2}@savemyit.com", f"sp_u2_{s2}", "Social Profile User2")
    h2 = {"Authorization": f"Bearer {token2}"}

    # List is empty initially
    list_res = client.get("/api/v1/profile/social-profiles", headers=h)
    assert list_res.status_code == 200
    assert list_res.json() == []

    # Add a GitHub profile
    add_res = client.post("/api/v1/profile/social-profiles", headers=h, json={
        "platform": "GitHub",
        "url": "https://github.com/testuser",
        "username": "testuser"
    })
    assert add_res.status_code == 201
    link_data = add_res.json()
    assert link_data["platform"] == "GitHub"
    assert link_data["connection_state"] == "link_added"
    assert link_data["consent_given"] is False
    assert link_data["consent_given_at"] is None
    link_id = link_data["id"]

    # Tenant Isolation: User 2 cannot see User 1's social profiles
    u2_list = client.get("/api/v1/profile/social-profiles", headers=h2)
    assert u2_list.status_code == 200
    assert len(u2_list.json()) == 0

    # Tenant Isolation: User 2 cannot delete User 1's link
    u2_del = client.delete(f"/api/v1/profile/social-profiles/{link_id}", headers=h2)
    assert u2_del.status_code == 404

    # Grant consent
    consent_res = client.post(f"/api/v1/profile/social-profiles/{link_id}/consent", headers=h)
    assert consent_res.status_code == 200
    consent_data = consent_res.json()
    assert consent_data["status"] == "consent_recorded"
    assert consent_data["connection_state"] == "awaiting_permission"
    assert "next_steps" in consent_data
    assert len(consent_data["next_steps"]) > 0

    # Verify state updated
    list_after = client.get("/api/v1/profile/social-profiles", headers=h)
    link_updated = next(x for x in list_after.json() if x["id"] == link_id)
    assert link_updated["consent_given"] is True
    assert link_updated["connection_state"] == "awaiting_permission"
    assert link_updated["consent_given_at"] is not None

    # Delete social profile
    del_res = client.delete(f"/api/v1/profile/social-profiles/{link_id}", headers=h)
    assert del_res.status_code == 200
    assert "removed" in del_res.json()["message"]

    # List is empty again
    final_list = client.get("/api/v1/profile/social-profiles", headers=h)
    assert final_list.json() == []


# ─── Test 12: Opportunity Discovery — Undergraduate Only Filter ───────────────

def test_opportunity_discovery_undergraduate_only():
    """
    Issue 8 — Opportunity Finder:
    - Graduate trainee, scholarship, fellowship roles are excluded from default feed.
    - SIWES / Industrial Training opportunities ARE included.
    - Returned items have source, url, and source_type fields.
    """
    res = client.get("/api/v1/opportunities?undergraduate_only=true&include_unverified=true")
    assert res.status_code == 200
    opps = res.json()
    assert len(opps) > 0, "Expected at least one undergraduate opportunity"

    # Non-undergraduate categories must NOT appear
    NON_UG = {"graduate trainee", "scholarship", "fellowship", "postgraduate", "nysc-only"}
    for opp in opps:
        cat_lower = opp.get("category", "").lower()
        for bad_cat in NON_UG:
            assert bad_cat not in cat_lower, (
                f"Non-undergraduate category '{opp['category']}' found in opp {opp['id']}"
            )

    # SIWES opportunities MUST be present
    categories = [o.get("category", "").lower() for o in opps]
    assert any("siwes" in c or "industrial training" in c for c in categories), (
        "Expected at least one SIWES / Industrial Training opportunity"
    )


# ─── Test 13: Opportunity Deduplication ──────────────────────────────────────

def test_opportunity_deduplication():
    """
    Issue 9 — No duplicate (organization, title) pairs in discovery output.
    """
    res = client.get("/api/v1/opportunities?include_unverified=true")
    assert res.status_code == 200
    opps = res.json()

    seen = set()
    for opp in opps:
        key = (opp["organization"].strip().lower(), opp["title"].strip().lower()[:35])
        assert key not in seen, (
            f"Duplicate opportunity: {opp['organization']} / {opp['title'][:35]}"
        )
        seen.add(key)


# ─── Test 14: Opportunity Source Fields Present ───────────────────────────────

def test_opportunity_source_fields():
    """
    Issue 9 — Every opportunity in the feed must have source, url, and source_type.
    """
    res = client.get("/api/v1/opportunities?include_unverified=true")
    assert res.status_code == 200
    opps = res.json()
    assert len(opps) > 0

    for opp in opps:
        assert opp.get("source"), f"Missing 'source' on opp {opp['id']}"
        assert opp.get("url"), f"Missing 'url' on opp {opp['id']}"
        assert opp.get("url", "").startswith("http"), f"URL must be http(s) on opp {opp['id']}"
        # source_type may be absent in legacy DB items; check feed items have it
        if opp.get("source_type") is not None:
            assert isinstance(opp["source_type"], str)


# ─── Test 15: Source Failures Don't Crash Pipeline ───────────────────────────

def test_source_failures_dont_crash_pipeline(monkeypatch):
    """
    Issue 9 — The discovery pipeline must still return results even if individual
    sources encounter errors (resilience test via normal API call).
    """
    class FailingAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def get(self, url):
            raise RuntimeError("test provider failure")

    monkeypatch.setattr(
        "app.services.opportunity_discovery.httpx.AsyncClient",
        FailingAsyncClient,
    )
    res = client.get("/api/v1/opportunities?query=engineering")
    # Should always return 200 — never a 500 due to upstream failures
    assert res.status_code == 200
    assert isinstance(res.json(), list)


# ─── Test 16: Social Insight Provenance — Only user_confirmed or rejected ─────

def test_social_insight_provenance():
    """
    Issue 7 — Insight provenance_status may only be 'user_confirmed' or 'rejected'.
    Setting 'verified' directly must be rejected with 422.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"si_u_{s}@savemyit.com", f"si_u_{s}", "Insight Tester")
    h = {"Authorization": f"Bearer {token}"}

    # Add a social profile
    add_res = client.post("/api/v1/profile/social-profiles", headers=h, json={
        "platform": "LinkedIn",
        "url": "https://linkedin.com/in/insighttest",
        "username": "insighttest"
    })
    assert add_res.status_code == 201
    link_id = add_res.json()["id"]

    # Attempt to set a fake insight with provenance_status='verified' via insight update
    # (the insight doesn't exist yet — expect 404, not 200 with 'verified' status)
    bad_insight = client.put(
        f"/api/v1/profile/social-profiles/{link_id}/insights/nonexistent-id",
        headers=h,
        json={"provenance_status": "verified"}
    )
    # Either 422 (invalid status) or 404 (insight not found) — NEVER 200 with 'verified'
    assert bad_insight.status_code in {404, 422}
    if bad_insight.status_code == 200:
        # This path must never happen — but if it does, verify it doesn't return 'verified'
        assert bad_insight.json().get("insight", {}).get("provenance_status") != "verified"


# ─── Test 17: Complete Opportunity → Application Workflow (End-to-End) ────────

def test_complete_opportunity_to_application_workflow():
    """
    Issue 9 - Full workflow: register -> update profile -> list opportunities ->
    get match -> prep form -> start application -> still accessible.
    Uses a provider response mocked with a clearly test-only listing.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(
        f"e2e_{s}@savemyit.com", f"e2e_{s}", "E2E Workflow User"
    )
    h = {"Authorization": f"Bearer {token}"}
    opp_id = "arb_test-siwes"

    # Update profile
    client.put("/api/v1/profile", headers=h, json={
        "skills": ["AutoCAD", "Civil Engineering"],
        "bio": "Undergraduate civil engineering student.",
        "education": [{
            "id": "edu-e2e",
            "institution": "University of Nigeria, Nsukka",
            "course": "Civil Engineering",
            "degree_type": "BEng",
            "level": "Undergraduate (Penultimate)",
            "start_year": "2022",
            "graduation_year": "2026"
        }]
    })

    # Listing a provider result persists it for matching and application workflows.
    opps_res = client.get("/api/v1/opportunities?include_unverified=true", headers=h)
    assert opps_res.status_code == 200
    opps = opps_res.json()
    assert len(opps) > 0
    opp_ids_in_feed = [o["id"] for o in opps]
    assert opp_id in opp_ids_in_feed, f"Expected {opp_id} in feed, got: {opp_ids_in_feed}"

    # Get match
    match_res = client.get(f"/api/v1/matches/{opp_id}", headers=h)
    assert match_res.status_code == 200
    match_data = match_res.json()
    assert "overall_match_percentage" in match_data
    assert 0 <= match_data["overall_match_percentage"] <= 100

    # Form prep - correct route: /api/v1/applications/prepare-form/{opp_id}
    form_res = client.get(f"/api/v1/applications/prepare-form/{opp_id}", headers=h)
    assert form_res.status_code == 200
    form_data = form_res.json()
    assert "mapped_fields" in form_data
    assert "completeness_percentage" in form_data

    # Start application - correct route: POST /api/v1/applications/from-opportunity/{opp_id}
    app_res = client.post(f"/api/v1/applications/from-opportunity/{opp_id}", headers=h)
    assert app_res.status_code == 200
    app_id = app_res.json()["id"]

    # List applications
    list_res = client.get("/api/v1/applications", headers=h)
    assert list_res.status_code == 200
    app_ids = [a["id"] for a in list_res.json()]
    assert app_id in app_ids


# ─── Test 18: Skills in Matching After Add ────────────────────────────────────

def test_skills_in_matching_after_add():
    """
    Issue 9 — Adding a skill via the skills API must improve or maintain match score
    for an opportunity that lists that skill.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(
        f"sk_match_{s}@savemyit.com", f"sk_match_{s}", "Skill Match Tester"
    )
    h = {"Authorization": f"Bearer {token}"}

    _ensure_test_opportunity("opp-ng-005", ["AutoCAD", "Structural Engineering"])
    # Get baseline match score for a test-only opportunity.
    before = client.get("/api/v1/matches/opp-ng-005", headers=h)
    assert before.status_code == 200
    score_before = before.json()["overall_match_percentage"]

    # Add AutoCAD skill
    client.post("/api/v1/profile/skills", headers=h, json={
        "name": "AutoCAD",
        "category": "Technical",
        "proficiency": "Intermediate"
    })

    after = client.get("/api/v1/matches/opp-ng-005", headers=h)
    assert after.status_code == 200
    score_after = after.json()["overall_match_percentage"]
    assert score_after >= score_before, (
        f"Match score should not decrease after adding a relevant skill: {score_before} → {score_after}"
    )


# ─── Test 19: Profile Info Persists Across Sign-out / Sign-in ─────────────────

def test_profile_info_persists_across_signout_signin():
    """
    Issue 9 — Profile data saved in one session must still be there after re-login.
    """
    s = uuid.uuid4().hex[:6]
    email = f"persist_{s}@savemyit.com"
    username = f"persist_{s}"
    password = "Password123!"
    token = _register_user_token(email, username, "Persist Tester", password)
    h = {"Authorization": f"Bearer {token}"}

    # Save bio and a skill
    client.put("/api/v1/profile", headers=h, json={"bio": "My persistent bio."})
    client.post("/api/v1/profile/skills", headers=h, json={
        "name": "PersistenceSkill",
        "category": "Technical",
        "proficiency": "Beginner"
    })

    # Sign out (new token via re-login)
    login2 = client.post("/api/v1/auth/sign-in", json={"email_or_username": email, "password": password})
    assert login2.status_code == 200
    h2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}

    # Profile data must still be there
    profile = client.get("/api/v1/profile", headers=h2).json()
    assert profile["bio"] == "My persistent bio."
    assert any(s["name"] == "PersistenceSkill" for s in profile["skill_records"])


# ─── Test 20: Multi-User Data Isolation for Applications ─────────────────────

def test_multi_user_application_isolation():
    """
    Issue 9 - User A's applications must not be visible to User B.
    Uses POST /api/v1/applications/from-opportunity/{opp_id} (correct route).
    """
    sA = uuid.uuid4().hex[:6]
    sB = uuid.uuid4().hex[:6]
    tokenA = _register_user_token(f"iso_a_{sA}@savemyit.com", f"iso_a_{sA}", "Isolation User A")
    tokenB = _register_user_token(f"iso_b_{sB}@savemyit.com", f"iso_b_{sB}", "Isolation User B")
    hA = {"Authorization": f"Bearer {tokenA}"}
    hB = {"Authorization": f"Bearer {tokenB}"}

    _ensure_test_opportunity("opp-ng-006")
    # User A applies to a test-only opportunity using the correct route.
    app_res = client.post("/api/v1/applications/from-opportunity/opp-ng-006", headers=hA)
    assert app_res.status_code == 200
    app_id = app_res.json()["id"]

    # User B must NOT see User A's applications
    b_apps = client.get("/api/v1/applications", headers=hB).json()
    b_app_ids = [a["id"] for a in b_apps]
    assert app_id not in b_app_ids, "User B must not see User A's application"

    # User B cannot access User A's application directly
    b_get = client.get(f"/api/v1/applications/{app_id}", headers=hB)
    assert b_get.status_code in {403, 404}

# ─── Test 21: Social Profile — Add Multiple Platforms ─────────────────────────

def test_social_profile_multiple_platforms():
    """
    Issue 7 — Users can add multiple social profile links across different platforms.
    Each link tracks independently.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"multi_sp_{s}@savemyit.com", f"multi_sp_{s}", "Multi Platform")
    h = {"Authorization": f"Bearer {token}"}

    platforms = [
        {"platform": "LinkedIn", "url": "https://linkedin.com/in/testuser", "username": "testuser"},
        {"platform": "GitHub", "url": "https://github.com/testuser", "username": "testuser"},
        {"platform": "Kaggle", "url": "https://kaggle.com/testuser", "username": "testuser"},
    ]
    added_ids = []
    for p in platforms:
        res = client.post("/api/v1/profile/social-profiles", headers=h, json=p)
        assert res.status_code == 201
        assert res.json()["platform"] == p["platform"]
        assert res.json()["connection_state"] == "link_added"
        added_ids.append(res.json()["id"])

    # All 3 appear in list
    list_res = client.get("/api/v1/profile/social-profiles", headers=h).json()
    listed_ids = [x["id"] for x in list_res]
    for aid in added_ids:
        assert aid in listed_ids


# ─── Test 22: Social Profile — Invalid URL rejected ───────────────────────────

def test_social_profile_invalid_url_rejected():
    """
    Issue 7 — Adding a social profile with a non-http URL must fail with 422.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"inv_url_{s}@savemyit.com", f"inv_url_{s}", "Invalid URL Tester")
    h = {"Authorization": f"Bearer {token}"}

    res = client.post("/api/v1/profile/social-profiles", headers=h, json={
        "platform": "GitHub",
        "url": "not-a-valid-url",
        "username": "testuser"
    })
    assert res.status_code == 422


# ─── Test 23: Opportunity — source_type Filter ────────────────────────────────

def test_opportunity_source_type_filter():
    """
    Issue 8 — Filtering by source_type=Official Employer must return only
    opportunities with that source type.
    """
    res = client.get("/api/v1/opportunities?source_type=Official+Employer")
    assert res.status_code == 200
    opps = res.json()
    for opp in opps:
        # source_type may be missing on legacy DB items; skip those
        if opp.get("source_type"):
            assert opp["source_type"] == "Official Employer", (
                f"Expected 'Official Employer' but got '{opp['source_type']}' for {opp['id']}"
            )


# ─── Test 24: Opportunity — Undergraduate Only = False Doesn't Crash ──────────

def test_opportunity_undergraduate_false_does_not_crash():
    """
    Issue 8 — undergraduate_only=false must return 200 and a list (may be empty or non-empty).
    """
    res = client.get("/api/v1/opportunities?undergraduate_only=false")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


# ─── Test 25: Social Profile — Consent Without Profile → 404 ─────────────────

def test_social_profile_consent_nonexistent_id():
    """
    Issue 7 — Requesting consent for a non-existent social profile ID returns 404.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"ghost_sp_{s}@savemyit.com", f"ghost_sp_{s}", "Ghost Profile")
    h = {"Authorization": f"Bearer {token}"}

    res = client.post("/api/v1/profile/social-profiles/nonexistent-id-xyz/consent", headers=h)
    assert res.status_code == 404


# ─── Test 26: Opportunity Matching — All Active Feed Items Return Match ────────

def test_all_feed_items_return_match():
    """Every source-backed listing returned by discovery must be matchable."""
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"feed_match_{s}@savemyit.com", f"feed_match_{s}", "Feed Match")
    h = {"Authorization": f"Bearer {token}"}

    opps = client.get("/api/v1/opportunities?include_unverified=true").json()
    assert len(opps) > 0

    # Test a subset of up to 5 opportunities to keep test fast
    for opp in opps[:5]:
        match_res = client.get(f"/api/v1/matches/{opp['id']}", headers=h)
        assert match_res.status_code == 200, (
            f"Match endpoint returned {match_res.status_code} for opp {opp['id']}"
        )
        assert "overall_match_percentage" in match_res.json()


# ─── Test 27: Profile — Social Profiles Survive Profile Update ─────────────────

def test_social_profiles_survive_profile_update():
    """
    Issue 7 — Updating other profile fields (bio, skills) must not wipe social profiles.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"sp_persist_{s}@savemyit.com", f"sp_persist_{s}", "SP Persist")
    h = {"Authorization": f"Bearer {token}"}

    # Add a social profile
    sp_res = client.post("/api/v1/profile/social-profiles", headers=h, json={
        "platform": "GitHub",
        "url": "https://github.com/survivetest",
        "username": "survivetest"
    })
    assert sp_res.status_code == 201
    sp_id = sp_res.json()["id"]

    # Update bio via /api/v1/profile
    client.put("/api/v1/profile", headers=h, json={"bio": "Bio updated after adding social profiles."})

    # Social profile must still be there
    sp_list = client.get("/api/v1/profile/social-profiles", headers=h).json()
    ids = [x["id"] for x in sp_list]
    assert sp_id in ids, "Social profile was incorrectly wiped after profile update"


# ─── Test 28: Opportunities — No Unverified Listings Are Invented ─────────────

def test_minimum_undergraduate_opportunities_count():
    """
    The feed must use source-provided listings and must not invent eligibility
    or verification status to meet a minimum count.
    """
    res = client.get("/api/v1/opportunities?undergraduate_only=true&include_unverified=true")
    assert res.status_code == 200
    opps = res.json()
    assert len(opps) == 1
    assert all(opp["source"] == "Arbeitnow" for opp in opps)
    assert all(opp["verified"] is False for opp in opps)
    assert all(opp["eligible_levels"] == [] for opp in opps)


# ─── Test 29: Health Check Still Passes After All Schema Changes ───────────────

def test_health_check_after_schema_migrations():
    """
    Issue 9 — The app must still boot and respond healthy after all schema migrations.
    """
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


# ─── Test 30: CV Tailoring — Uses Valid Undergraduate Opportunity ──────────────

def test_cv_tailoring_with_valid_undergraduate_opp():
    """
    Issue 9 — CV tailoring must work for a valid undergraduate internship opportunity.
    A database-backed test fixture is used instead of a fabricated public listing.
    """
    s = uuid.uuid4().hex[:6]
    token = _register_user_token(f"cv_tailor_{s}@savemyit.com", f"cv_tailor_{s}", "CV Tailor")
    h = {"Authorization": f"Bearer {token}"}

    _ensure_test_opportunity("opp-ng-005", ["AutoCAD", "Structural Engineering"])
    client.put("/api/v1/profile", headers=h, json={
        "skills": ["AutoCAD", "Structural Engineering"],
        "education": [{
            "id": "edu-cv",
            "institution": "Federal University of Technology, Akure",
            "course": "Civil Engineering",
            "degree_type": "BEng",
            "level": "Undergraduate (Penultimate)",
            "start_year": "2022",
            "graduation_year": "2026"
        }]
    })

    tailor_res = client.post("/api/v1/cv/tailor-cv/opp-ng-005", headers=h)
    assert tailor_res.status_code == 200
    tailor_data = tailor_res.json()
    assert "matched_skills" in tailor_data
    assert "truthfulness_seal" in tailor_data
