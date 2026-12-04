import uuid
import json
from typing import Any
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.db_models import (
    DBUser, DBProfile, DBDocument, DBOpportunity, DBApplication, DBSavedOpportunity, init_db
)
from app.models.schemas import FullProfile, ProfileUpdate, UserUpdate, PERSONAL_DETAIL_FIELDS
from app.core.security import hash_password

# Opportunity rows that may be shown, matched and used for applications. These are the
# source names written by the live adapters; rows from any other origin (for example
# legacy demo seeds) are never surfaced as opportunities.
PUBLIC_OPPORTUNITY_SOURCES = (
    "Arbeitnow",
    "Chevron Official Careers",
    "Official employer posting (found via Brave)",
    "Shell Nigeria Official Careers",
    "Seplat Energy Official Careers",
    "MTN Nigeria Official Careers",
    "Microsoft Official Careers",
    "Moniepoint Official Careers",
    "MyJobMag",
    "HotNigerianJobs",
    "Opportunities For Africans",
    "OpportunityDesk",
    "Jobicy",
    "Remotive",
    "JSearch (Google Jobs)",
    "Serper (Social & Web)",
    "Serper (LinkedIn)",
    "Serper (X / Twitter)",
    "Tavily Web & Social",
)

ALLOWED_SKILL_PROVENANCE = {"self_reported", "evidence_uploaded", "pending_confirmation", "rejected"}


class DuplicateAccountError(ValueError):
    pass


def _loads(raw: str | None, default: Any) -> Any:
    try:
        value = json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def _guard_verified_records(
    incoming: list[dict[str, Any]], existing: list[dict[str, Any]], flags: dict[str, Any]
) -> list[dict[str, Any]]:
    """Prevent clients from self-asserting verification.

    ``flags`` maps a field name to its unverified fallback. A record keeps a
    verified value only if the stored record with the same id already had it
    (SavemyIT has no automated verification flow that could set it).
    """
    previous = {str(item.get("id")): item for item in existing if isinstance(item, dict)}
    for record in incoming:
        prior = previous.get(str(record.get("id")), {})
        for field, fallback in flags.items():
            value = record.get(field)
            claims_verified = value is True or value == "verified"
            if claims_verified and prior.get(field) != value:
                record[field] = fallback
    return incoming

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
        display_name: str | None = None, username: str | None = None
    ) -> DBUser:
        """Create the user and linked profile in a single transaction."""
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
            personal_details_data=json.dumps({}),
            onboarding_completed=False,
            onboarding_step=1
        )
        db.add(profile)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise DuplicateAccountError("An account with this email or username already exists.") from exc
        db.refresh(user)
        return user

    def _set_username(self, db: Session, user: DBUser, username: str) -> None:
        existing = db.query(DBUser).filter(DBUser.username == username, DBUser.id != user.id).first()
        if existing:
            raise ValueError("Username is already taken by another account.")
        user.username = username

    def _commit_unique(self, db: Session) -> None:
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ValueError("Username is already taken by another account.") from exc

    def update_user_account(self, db: Session, user_id: str, updates: UserUpdate) -> DBUser:
        user = self.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
            
        fields = updates.model_fields_set
        if "username" in fields and updates.username is not None:
            self._set_username(db, user, updates.username)

        if updates.display_name is not None and updates.display_name.strip():
            user.display_name = updates.display_name.strip()

        if updates.full_name is not None:
            cleaned = updates.full_name.strip()
            if len(cleaned) < 2:
                raise ValueError("Full name must be at least 2 characters.")
            user.full_name = cleaned

        if "avatar_url" in fields:
            user.avatar_url = updates.avatar_url

        self._commit_unique(db)
        db.refresh(user)
        return user

    def get_full_profile(self, db: Session, user_id: str) -> FullProfile | None:
        user = self.get_user_by_id(db, user_id)
        if not user or not user.profile:
            return None
        p = user.profile
        personal = _loads(getattr(p, "personal_details_data", None), {})
        return FullProfile(
            **{name: personal.get(name) for name in PERSONAL_DETAIL_FIELDS if personal.get(name)},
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
            education=_loads(p.education_data, []),
            skills=_loads(p.skills_data, []),
            skill_records=_loads(getattr(p, "skill_records_data", None), []),
            experience=_loads(p.experience_data, []),
            projects=_loads(p.projects_data, []),
            certifications=_loads(p.certifications_data, []),
            achievements=_loads(p.achievements_data, []),
            links=_loads(p.links_data, []),
            social_profiles=_loads(getattr(p, "social_profiles_data", None), []),
            reusable_vault=_loads(getattr(p, "reusable_vault_data", None), {}),
            preferences=_loads(p.preferences_data, {}),
            onboarding_completed=p.onboarding_completed,
            onboarding_step=p.onboarding_step
        )

    def update_profile(
        self, db: Session, user_id: str, updates: ProfileUpdate, *, trusted: bool = False
    ) -> FullProfile:
        """Apply a profile update.

        ``trusted=False`` (the public ``PUT /profile`` path) enforces server-owned
        fields: clients cannot mark records verified, attach other users' documents
        as evidence, or rewrite social-profile consent/analysis state.
        """
        user = self.get_user_by_id(db, user_id)
        if not user or not user.profile:
            raise ValueError("User profile not found")
        p = user.profile

        if updates.full_name is not None:
            cleaned = updates.full_name.strip()
            if len(cleaned) < 2:
                raise ValueError("Full name must be at least 2 characters.")
            user.full_name = cleaned
        if updates.display_name is not None and updates.display_name.strip():
            user.display_name = updates.display_name.strip()
        if updates.username is not None:
            self._set_username(db, user, updates.username)

        personal = _loads(getattr(p, "personal_details_data", None), {})
        personal_changed = False
        for name in PERSONAL_DETAIL_FIELDS:
            value = getattr(updates, name, None)
            if value is not None:
                personal[name] = value.strip() or None
                personal_changed = True
        if personal_changed:
            p.personal_details_data = json.dumps(personal)

        if updates.headline is not None: p.headline = updates.headline
        if updates.phone is not None: p.phone = updates.phone
        if updates.country is not None: p.country = updates.country
        if updates.region is not None: p.region = updates.region
        if updates.city is not None: p.city = updates.city
        if updates.bio is not None: p.bio = updates.bio

        owned_doc_ids = None
        if not trusted:
            owned_doc_ids = {
                doc_id for (doc_id,) in db.query(DBDocument.id).filter(DBDocument.user_id == user_id).all()
            }

        if updates.education is not None:
            education = [e.model_dump() for e in updates.education]
            if not trusted:
                education = _guard_verified_records(
                    education, _loads(p.education_data, []),
                    {"is_verified": False, "evidence_status": "self_reported", "provenance": "self_reported"},
                )
                for record in education:
                    if record.get("evidence_document_id") and record["evidence_document_id"] not in owned_doc_ids:
                        record["evidence_document_id"] = None
                        record["evidence_document_name"] = None
            p.education_data = json.dumps(education)
        if updates.skills is not None:
            p.skills_data = json.dumps([s.strip() for s in updates.skills if isinstance(s, str) and s.strip()])
        if updates.skill_records is not None:
            skill_records = [sr.model_dump() for sr in updates.skill_records]
            if not trusted:
                for record in skill_records:
                    doc_id = record.get("supporting_evidence_doc_id")
                    if doc_id and doc_id not in owned_doc_ids:
                        record["supporting_evidence_doc_id"] = None
                        record["supporting_evidence_name"] = None
                    if record.get("provenance_status") not in ALLOWED_SKILL_PROVENANCE:
                        record["provenance_status"] = (
                            "evidence_uploaded" if record.get("supporting_evidence_doc_id") else "self_reported"
                        )
            p.skill_records_data = json.dumps(skill_records)
            # Keep string skills array in sync for backward compatibility
            rec_names = [sr.name for sr in updates.skill_records if sr.name]
            existing_skills = json.loads(p.skills_data or "[]")
            for r in rec_names:
                if r not in existing_skills:
                    existing_skills.append(r)
            p.skills_data = json.dumps(existing_skills)
        provenance_guard = {"provenance": "self_reported"}
        if updates.experience is not None:
            records = [exp.model_dump() for exp in updates.experience]
            if not trusted:
                records = _guard_verified_records(records, _loads(p.experience_data, []), provenance_guard)
            p.experience_data = json.dumps(records)
        if updates.projects is not None:
            records = [prj.model_dump() for prj in updates.projects]
            if not trusted:
                records = _guard_verified_records(records, _loads(p.projects_data, []), provenance_guard)
            p.projects_data = json.dumps(records)
        if updates.certifications is not None:
            records = [c.model_dump() for c in updates.certifications]
            if not trusted:
                records = _guard_verified_records(records, _loads(p.certifications_data, []), provenance_guard)
            p.certifications_data = json.dumps(records)
        if updates.achievements is not None:
            p.achievements_data = json.dumps(updates.achievements)
        if updates.links is not None:
            links = [link.model_dump() for link in updates.links]
            if not trusted:
                previous_links = _loads(p.links_data, [])
                for index, link in enumerate(links):
                    prior = previous_links[index] if index < len(previous_links) else {}
                    if link.get("verified") and not (
                        isinstance(prior, dict) and prior.get("verified") and prior.get("url") == link.get("url")
                    ):
                        link["verified"] = False
            p.links_data = json.dumps(links)
        if updates.social_profiles is not None:
            social = [sp.model_dump() for sp in updates.social_profiles]
            if not trusted:
                # Consent and analysis state only change through the dedicated endpoints.
                stored = {
                    str(item.get("id")): item
                    for item in _loads(getattr(p, "social_profiles_data", None), [])
                    if isinstance(item, dict)
                }
                for record in social:
                    prior = stored.get(str(record.get("id")))
                    for field, default in (
                        ("connection_state", "link_added"), ("consent_given", False),
                        ("consent_given_at", None), ("last_analysed_at", None), ("insights", []),
                    ):
                        record[field] = prior.get(field, default) if prior else default
            p.social_profiles_data = json.dumps(social)
        if updates.reusable_vault is not None:
            p.reusable_vault_data = json.dumps(updates.reusable_vault.model_dump())
        if updates.preferences is not None:
            p.preferences_data = json.dumps(updates.preferences.model_dump())
        if updates.onboarding_completed is not None:
            p.onboarding_completed = updates.onboarding_completed
        if updates.onboarding_step is not None:
            p.onboarding_step = updates.onboarding_step

        self._commit_unique(db)
        db.refresh(p)
        db.refresh(user)
        return self.get_full_profile(db, user_id)

    # Documents
    def save_document(
        self, db: Session, user_id: str, filename: str, original_filename: str,
        file_type: str, file_size: int, doc_type: str = "cv", extracted_text: str | None = None,
        file_sha256: str | None = None,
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
            file_sha256=file_sha256,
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

    def get_user_documents_by_ids(self, db: Session, user_id: str, doc_ids: list[str]) -> list[DBDocument]:
        if not doc_ids:
            return []
        return (
            db.query(DBDocument)
            .filter(DBDocument.user_id == user_id, DBDocument.id.in_(doc_ids))
            .all()
        )

    def delete_document(self, db: Session, doc_id: str, user_id: str) -> bool:
        doc = self.get_document_by_id(db, doc_id, user_id)
        if not doc:
            return False
        db.delete(doc)
        db.commit()
        return True

    # Opportunities
    def _public_opportunities(self, db: Session):
        return (
            db.query(DBOpportunity)
            .filter(DBOpportunity.source.in_(PUBLIC_OPPORTUNITY_SOURCES))
            .filter(~DBOpportunity.url.like("%.example/%"))
        )

    def get_opportunities(self, db: Session) -> list[DBOpportunity]:
        return self._public_opportunities(db).all()

    def get_public_opportunity(self, db: Session, opp_id: str) -> DBOpportunity | None:
        return self._public_opportunities(db).filter(DBOpportunity.id == opp_id).first()

    def get_saved_opportunity_ids(self, db: Session, user_id: str) -> set[str]:
        return {
            opp_id for (opp_id,) in
            db.query(DBSavedOpportunity.opportunity_id).filter(DBSavedOpportunity.user_id == user_id).all()
        }

    def toggle_saved_opportunity(self, db: Session, user_id: str, opp_id: str) -> bool:
        """Toggle the user's bookmark; returns True when the opportunity is now saved."""
        existing = (
            db.query(DBSavedOpportunity)
            .filter(DBSavedOpportunity.user_id == user_id, DBSavedOpportunity.opportunity_id == opp_id)
            .first()
        )
        if existing:
            db.delete(existing)
            db.commit()
            return False
        db.add(DBSavedOpportunity(id=f"sav_{uuid.uuid4().hex[:16]}", user_id=user_id, opportunity_id=opp_id))
        try:
            db.commit()
        except IntegrityError:
            # A concurrent request saved it first; the end state is "saved".
            db.rollback()
        return True

    def get_opportunity(self, db: Session, opp_id: str) -> DBOpportunity | None:
        return db.query(DBOpportunity).filter(DBOpportunity.id == opp_id).first()

    def upsert_discovered_opportunities(self, db: Session, items: list[dict]) -> None:
        seen_ids = set()
        unique_items = []
        for it in items:
            if it.get("id") and it["id"] not in seen_ids:
                seen_ids.add(it["id"])
                unique_items.append(it)
        if not unique_items:
            return
        existing_rows = {
            row.id: row
            for row in db.query(DBOpportunity).filter(DBOpportunity.id.in_(list(seen_ids))).all()
        }
        for item in unique_items:
            opportunity = existing_rows.get(item["id"])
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
        try:
            db.commit()
        except IntegrityError:
            # A concurrent discovery request inserted the same listing; theirs wins.
            db.rollback()

    # Applications
    def get_user_applications(self, db: Session, user_id: str) -> list[DBApplication]:
        return db.query(DBApplication).filter(DBApplication.user_id == user_id).order_by(DBApplication.created_at.desc()).all()

    def get_user_application(
        self, db: Session, app_id: str, user_id: str, *, for_update: bool = False
    ) -> DBApplication | None:
        query = db.query(DBApplication).filter(DBApplication.id == app_id, DBApplication.user_id == user_id)
        if for_update:
            # Row lock on PostgreSQL serialises concurrent edit/approve/submit requests.
            query = query.with_for_update()
        return query.first()

    def save_application(self, db: Session, app: DBApplication) -> DBApplication:
        db.add(app)
        db.commit()
        db.refresh(app)
        return app


repo = MultiUserRepository()
