import pytest
import os
import json
import uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine, select, inspect
from app.models.db_models import (
    Base, DBUser, DBProfile, DBOpportunity, DBDocument, DBApplication, DBApprovalRecord
)
from app.scripts.migrate_to_supabase import migrate_to_supabase

def test_supabase_migration_idempotent_and_preserves_all_relations(tmp_path):
    # 1. Create a simulated source SQLite database with full data
    src_db_file = tmp_path / "source_test.db"
    src_url = f"sqlite:///{src_db_file}"
    src_engine = create_engine(src_url)
    Base.metadata.create_all(bind=src_engine)

    # 2. Populate source with rich representative data across all 6 tables
    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    opp_id = f"opp_{uuid.uuid4().hex[:12]}"
    app_id = f"app_{uuid.uuid4().hex[:12]}"
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    appr_id = f"apr_{uuid.uuid4().hex[:12]}"
    prof_id = f"prf_{uuid.uuid4().hex[:12]}"

    now = datetime.now(timezone.utc)

    with src_engine.connect() as conn:
        # User
        conn.execute(Base.metadata.tables["users"].insert().values(
            id=user_id,
            email="test.student@example.com",
            username="test_student",
            hashed_password="hashed_pw_secret",
            full_name="Hikmah Test",
            display_name="Hikmah",
            is_active=True,
            token_version=0,
            created_at=now
        ))
        # Profile with JSON data
        conn.execute(Base.metadata.tables["profiles"].insert().values(
            id=prof_id,
            user_id=user_id,
            headline="Aspiring AI Engineer",
            education_data=json.dumps([{
                "institution": "University of Lagos",
                "course": "Computer Engineering",
                "degree_type": "BSc",
                "level": "Undergraduate"
            }]),
            skills_data=json.dumps(["Python", "FastAPI", "React"]),
            skill_records_data=json.dumps([{
                "name": "Python",
                "category": "Programming",
                "proficiency": "Advanced"
            }]),
            reusable_vault_data=json.dumps({"why_interested": "Dedicated to solving real problems."}),
            social_profiles_data=json.dumps([{
                "platform": "LinkedIn",
                "url": "https://linkedin.com/in/test"
            }]),
            preferences_data=json.dumps({"allow_remote": True}),
            onboarding_completed=True,
            onboarding_step=3,
            updated_at=now
        ))
        # Opportunity
        conn.execute(Base.metadata.tables["opportunities"].insert().values(
            id=opp_id,
            title="Software Engineering Intern",
            organization="Flutterwave",
            location="Lagos, Nigeria",
            country="Nigeria",
            is_remote=True,
            industry="Computer Science",
            category="Internship",
            deadline="2027-05-01",
            url="https://flutterwave.com/careers",
            description="Engineering internship placement.",
            requirements_data=json.dumps(["Python", "TypeScript"]),
            preferred_skills_data=json.dumps(["Git"]),
            verified=True,
            source="Official Employer"
        ))
        # Document
        conn.execute(Base.metadata.tables["documents"].insert().values(
            id=doc_id,
            user_id=user_id,
            filename=f"{user_id}_cv.pdf",
            original_filename="Hikmah_CV.pdf",
            file_type=".pdf",
            file_size=204800,
            document_type="cv",
            extracted_text="Experienced in Python and web development."
        ))
        # Application
        conn.execute(Base.metadata.tables["applications"].insert().values(
            id=app_id,
            user_id=user_id,
            opportunity_id=opp_id,
            opportunity_title="Software Engineering Intern",
            organization="Flutterwave",
            status="draft",
            cover_letter="Dear Hiring Manager...",
            version=1,
            content_hash="hash_v1_abc",
            is_approved=True,
            approved_hash="hash_v1_abc",
            created_at=now
        ))
        # Approval record
        conn.execute(Base.metadata.tables["approval_records"].insert().values(
            id=appr_id,
            application_id=app_id,
            user_id=user_id,
            application_version=1,
            content_hash="hash_v1_abc",
            user_confirmed=True,
            approved_at=now
        ))
        conn.commit()

    # 3. Create destination database (simulated PostgreSQL schema via isolated SQLite target)
    tgt_db_file = tmp_path / "target_test.db"
    tgt_url = f"sqlite:///{tgt_db_file}"

    # 4. Run migration to destination
    result = migrate_to_supabase(src_url, tgt_url)
    assert result["status"] == "success"
    assert result["summary"]["users"]["inserted"] == 1
    assert result["summary"]["profiles"]["inserted"] == 1
    assert result["summary"]["opportunities"]["inserted"] == 1
    assert result["summary"]["documents"]["inserted"] == 1
    assert result["summary"]["applications"]["inserted"] == 1
    assert result["summary"]["approval_records"]["inserted"] == 1

    # 5. Verify records and integrity on destination
    tgt_engine = create_engine(tgt_url)
    with tgt_engine.connect() as conn:
        user = conn.execute(select(Base.metadata.tables["users"]).where(Base.metadata.tables["users"].c.id == user_id)).first()
        assert user is not None
        assert user.email == "test.student@example.com"
        assert user.full_name == "Hikmah Test"

        profile = conn.execute(select(Base.metadata.tables["profiles"]).where(Base.metadata.tables["profiles"].c.user_id == user_id)).first()
        assert profile is not None
        skills = json.loads(profile.skills_data)
        assert "Python" in skills
        vault = json.loads(profile.reusable_vault_data)
        assert vault.get("why_interested") == "Dedicated to solving real problems."

        app = conn.execute(select(Base.metadata.tables["applications"]).where(Base.metadata.tables["applications"].c.id == app_id)).first()
        assert app is not None
        assert app.is_approved is True
        assert app.content_hash == "hash_v1_abc"

    # 6. Test Idempotency: Re-running migration does not duplicate or corrupt
    result_second = migrate_to_supabase(src_url, tgt_url)
    assert result_second["status"] == "success"
    assert result_second["summary"]["users"]["inserted"] == 0
    # Destination record count remains exactly 1 for all tables
    with tgt_engine.connect() as conn:
        for t_name in ["users", "profiles", "opportunities", "documents", "applications", "approval_records"]:
            rows = conn.execute(select(Base.metadata.tables[t_name])).fetchall()
            assert len(rows) == 1
