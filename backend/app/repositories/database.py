import uuid
import json
from sqlalchemy.orm import Session
from app.models.db_models import (
    DBUser, DBProfile, DBDocument, DBOpportunity, DBApplication, DBApprovalRecord, init_db
)
from app.models.schemas import (
    FullProfile, ProfileUpdate, Opportunity, Application, MatchResult, DocumentOut, UserUpdate
)
from app.core.security import hash_password

class MultiUserRepository:
    def __init__(self):
        init_db()

    def get_user_by_email(self, db: Session, email: str) -> DBUser | None:
        return db.query(DBUser).filter(DBUser.email == email.lower()).first()

    def get_user_by_username(self, db: Session, username: str) -> DBUser | None:
        return db.query(DBUser).filter(DBUser.username == username.lower()).first()

    def get_user_by_email_or_username(self, db: Session, identifier: str) -> DBUser | None:
        id_lower = identifier.lower().strip()
        user = db.query(DBUser).filter(DBUser.email == id_lower).first()
        if not user:
            user = db.query(DBUser).filter(DBUser.username == id_lower).first()
        return user

    def get_user_by_id(self, db: Session, user_id: str) -> DBUser | None:
        return db.query(DBUser).filter(DBUser.id == user_id).first()

    def create_user(
        self, db: Session, email: str, password: str, full_name: str,
        display_name: str = None, username: str = None
    ) -> DBUser:
        user = DBUser(
            id=f"usr_{uuid.uuid4().hex[:12]}",
            email=email.lower(),
            username=username.lower() if username else None,
            hashed_password=hash_password(password),
            full_name=full_name,
            display_name=display_name or full_name,
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create linked profile
        profile = DBProfile(
            id=f"prf_{uuid.uuid4().hex[:12]}",
            user_id=user.id,
            headline=None,
            education_data=json.dumps([]),
            skills_data=json.dumps([]),
            experience_data=json.dumps([]),
            projects_data=json.dumps([]),
            certifications_data=json.dumps([]),
            achievements_data=json.dumps([]),
            links_data=json.dumps([]),
            preferences_data=json.dumps({}),
            onboarding_completed=False,
            onboarding_step=1
        )
        db.add(profile)
        db.commit()
        return user

    def update_user_account(self, db: Session, user_id: str, updates: UserUpdate) -> DBUser:
        user = self.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
            
        if updates.username is not None:
            new_u = updates.username.lower().strip()
            existing = db.query(DBUser).filter(DBUser.username == new_u, DBUser.id != user_id).first()
            if existing:
                raise ValueError("Username is already taken by another account.")
            user.username = new_u
            
        if updates.display_name is not None:
            user.display_name = updates.display_name.strip()
            
        if updates.full_name is not None:
            user.full_name = updates.full_name.strip()
            
        if updates.avatar_url is not None:
            user.avatar_url = updates.avatar_url
            
        db.commit()
        db.refresh(user)
        return user

    def get_full_profile(self, db: Session, user_id: str) -> FullProfile | None:
        user = self.get_user_by_id(db, user_id)
        if not user or not user.profile:
            return None
        p = user.profile
        return FullProfile(
            id=p.id,
            user_id=user.id,
            full_name=user.full_name,
            display_name=user.display_name or user.full_name,
            username=user.username,
            email=user.email,
            headline=p.headline,
            phone=p.phone,
            country=p.country,
            region=p.region,
            city=p.city,
            bio=p.bio,
            education=json.loads(p.education_data or "[]"),
            skills=json.loads(p.skills_data or "[]"),
            skill_records=json.loads(getattr(p, "skill_records_data", "[]") or "[]"),
            experience=json.loads(p.experience_data or "[]"),
            projects=json.loads(p.projects_data or "[]"),
            certifications=json.loads(p.certifications_data or "[]"),
            achievements=json.loads(p.achievements_data or "[]"),
            links=json.loads(p.links_data or "[]"),
            social_profiles=json.loads(getattr(p, "social_profiles_data", "[]") or "[]"),
            reusable_vault=json.loads(getattr(p, "reusable_vault_data", "{}") or "{}"),
            preferences=json.loads(p.preferences_data or "{}"),
            onboarding_completed=p.onboarding_completed,
            onboarding_step=p.onboarding_step
        )

    def update_profile(self, db: Session, user_id: str, updates: ProfileUpdate) -> FullProfile:
        user = self.get_user_by_id(db, user_id)
        if not user or not user.profile:
            raise ValueError("User profile not found")
        p = user.profile

        if updates.display_name is not None:
            user.display_name = updates.display_name.strip()
        if updates.username is not None:
            new_u = updates.username.lower().strip()
            existing = db.query(DBUser).filter(DBUser.username == new_u, DBUser.id != user_id).first()
            if existing:
                raise ValueError("Username is already taken by another account.")
            user.username = new_u

        if updates.headline is not None: p.headline = updates.headline
        if updates.phone is not None: p.phone = updates.phone
        if updates.country is not None: p.country = updates.country
        if updates.region is not None: p.region = updates.region
        if updates.city is not None: p.city = updates.city
        if updates.bio is not None: p.bio = updates.bio

        if updates.education is not None:
            p.education_data = json.dumps([e.model_dump() for e in updates.education])
        if updates.skills is not None:
            p.skills_data = json.dumps(updates.skills)
        if updates.skill_records is not None:
            p.skill_records_data = json.dumps([sr.model_dump() for sr in updates.skill_records])
            # Keep string skills array in sync for backward compatibility
            rec_names = [sr.name for sr in updates.skill_records if sr.name]
            existing_skills = json.loads(p.skills_data or "[]")
            for r in rec_names:
                if r not in existing_skills:
                    existing_skills.append(r)
            p.skills_data = json.dumps(existing_skills)
        if updates.experience is not None:
            p.experience_data = json.dumps([exp.model_dump() for exp in updates.experience])
        if updates.projects is not None:
            p.projects_data = json.dumps([prj.model_dump() for prj in updates.projects])
        if updates.certifications is not None:
            p.certifications_data = json.dumps([c.model_dump() for c in updates.certifications])
        if updates.achievements is not None:
            p.achievements_data = json.dumps(updates.achievements)
        if updates.links is not None:
            p.links_data = json.dumps([l.model_dump() for l in updates.links])
        if updates.social_profiles is not None:
            p.social_profiles_data = json.dumps([sp.model_dump() for sp in updates.social_profiles])
        if updates.reusable_vault is not None:
            p.reusable_vault_data = json.dumps(updates.reusable_vault.model_dump())
        if updates.preferences is not None:
            p.preferences_data = json.dumps(updates.preferences.model_dump())
        if updates.onboarding_completed is not None:
            p.onboarding_completed = updates.onboarding_completed
        if updates.onboarding_step is not None:
            p.onboarding_step = updates.onboarding_step

        db.commit()
        db.refresh(p)
        db.refresh(user)
        return self.get_full_profile(db, user_id)

    # Documents
    def save_document(
        self, db: Session, user_id: str, filename: str, original_filename: str,
        file_type: str, file_size: int, doc_type: str = "cv", extracted_text: str = None
    ) -> DBDocument:
        doc = DBDocument(
            id=f"doc_{uuid.uuid4().hex[:12]}",
            user_id=user_id,
            filename=filename,
            original_filename=original_filename,
            file_type=file_type,
            file_size=file_size,
            document_type=doc_type,
            extracted_text=extracted_text,
            provenance="user_upload"
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    def get_user_documents(self, db: Session, user_id: str) -> list[DBDocument]:
        return db.query(DBDocument).filter(DBDocument.user_id == user_id).order_by(DBDocument.created_at.desc()).all()

    def get_document_by_id(self, db: Session, doc_id: str, user_id: str) -> DBDocument | None:
        return db.query(DBDocument).filter(DBDocument.id == doc_id, DBDocument.user_id == user_id).first()

    def delete_document(self, db: Session, doc_id: str, user_id: str) -> bool:
        doc = self.get_document_by_id(db, doc_id, user_id)
        if not doc:
            return False
        db.delete(doc)
        db.commit()
        return True

    # Opportunities
    def get_opportunities(self, db: Session) -> list[DBOpportunity]:
        return (
            db.query(DBOpportunity)
            .filter(DBOpportunity.source == "Arbeitnow")
            .filter(~DBOpportunity.url.like("%.example/%"))
            .all()
        )

    def get_public_opportunity(self, db: Session, opp_id: str) -> DBOpportunity | None:
        return (
            db.query(DBOpportunity)
            .filter(
                DBOpportunity.id == opp_id,
                DBOpportunity.source == "Arbeitnow",
                ~DBOpportunity.url.like("%.example/%"),
            )
            .first()
        )

    def get_opportunity(self, db: Session, opp_id: str) -> DBOpportunity | None:
        return db.query(DBOpportunity).filter(DBOpportunity.id == opp_id).first()

    def upsert_discovered_opportunities(self, db: Session, items: list[dict]) -> None:
        seen_ids = set()
        unique_items = []
        for it in items:
            if it.get("id") and it["id"] not in seen_ids:
                seen_ids.add(it["id"])
                unique_items.append(it)
        for item in unique_items:
            opportunity = self.get_opportunity(db, item["id"])
            values = {
                "title": item["title"],
                "organization": item["organization"],
                "department": item.get("department"),
                "location": item.get("location") or "Not specified by source",
                "country": item.get("country") or "Not specified by source",
                "is_remote": item.get("is_remote", False),
                "industry": item.get("industry") or "Not specified by source",
                "category": item.get("category") or "Opportunity",
                "employment_type": item.get("employment_type") or "Not specified by source",
                "duration": item.get("duration"),
                "compensation": item.get("compensation"),
                "deadline": item.get("deadline") or "",
                "publication_date": item.get("publication_date"),
                "url": item["url"],
                "description": item.get("description") or "",
                "requirements_data": json.dumps(item.get("requirements") or []),
                "preferred_skills_data": json.dumps(item.get("preferred_skills") or []),
                "eligible_levels_data": json.dumps(item.get("eligible_levels") or []),
                "source": item.get("source") or "External source (unverified)",
                "source_type": item.get("source_type") or "External job board",
                "verified": bool(item.get("verified", False)),
            }
            if opportunity is None:
                opportunity = DBOpportunity(id=item["id"], status="active", **values)
                db.add(opportunity)
            else:
                for name, value in values.items():
                    setattr(opportunity, name, value)
        db.commit()

    # Applications
    def get_user_applications(self, db: Session, user_id: str) -> list[DBApplication]:
        return db.query(DBApplication).filter(DBApplication.user_id == user_id).order_by(DBApplication.created_at.desc()).all()

    def get_user_application(self, db: Session, app_id: str, user_id: str) -> DBApplication | None:
        return db.query(DBApplication).filter(DBApplication.id == app_id, DBApplication.user_id == user_id).first()

    def save_application(self, db: Session, app: DBApplication) -> DBApplication:
        db.add(app)
        db.commit()
        db.refresh(app)
        return app

    def add_approval(self, db: Session, approval: DBApprovalRecord):
        db.add(approval)
        db.commit()

repo = MultiUserRepository()
