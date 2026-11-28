import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import (
    FullProfile, ProfileUpdate, SkillRecord, SkillCreate, SkillUpdate,
    SocialProfileLink, SocialProfileCreate, SocialProfileUpdate, SocialInsightUpdate
)
from app.repositories.database import repo
from app.core.auth import get_current_user

router = APIRouter()

SKILL_CATEGORIES = {"Technical", "Digital", "Professional", "Soft", "Industry-specific", "Languages", "Other"}
SKILL_PROFICIENCIES = {"Beginner", "Intermediate", "Advanced", "Expert"}
# "verified" is deliberately absent: SavemyIT has no independent verification flow.
CLIENT_SKILL_PROVENANCE = {"self_reported", "evidence_uploaded", "pending_confirmation", "rejected"}


def _validate_skill_fields(db: Session, user_id: str, payload) -> str | None:
    """Validate enumerations and evidence ownership; returns the owned evidence document name."""
    if payload.category is not None and payload.category not in SKILL_CATEGORIES:
        raise HTTPException(status_code=422, detail=f"Unknown skill category '{payload.category}'.")
    if payload.proficiency is not None and payload.proficiency not in SKILL_PROFICIENCIES:
        raise HTTPException(status_code=422, detail=f"Unknown proficiency level '{payload.proficiency}'.")
    if payload.years_of_experience is not None and not 0 <= payload.years_of_experience <= 60:
        raise HTTPException(status_code=422, detail="Years of experience must be between 0 and 60.")
    if payload.name is not None and len(payload.name) > 120:
        raise HTTPException(status_code=422, detail="Skill name is too long.")
    if payload.supporting_evidence_doc_id:
        doc = repo.get_document_by_id(db, payload.supporting_evidence_doc_id, user_id)
        if not doc:
            raise HTTPException(status_code=422, detail="Supporting evidence must be a document in your own vault.")
        return doc.original_filename
    return None


@router.get("", response_model=FullProfile)
def get_profile(
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return profile

@router.put("", response_model=FullProfile)
def update_profile(
    updates: ProfileUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        updated = repo.update_profile(db, current_user.id, updates)
        return updated
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

# Core Skills & Competencies CRUD Endpoints
@router.get("/skills", response_model=list[SkillRecord])
def list_skills(
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return profile.skill_records

@router.post("/skills", response_model=SkillRecord, status_code=status.HTTP_201_CREATED)
def add_skill(
    skill_in: SkillCreate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    
    cleaned_name = skill_in.name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=400, detail="Skill name cannot be empty.")
    evidence_name = _validate_skill_fields(db, current_user.id, skill_in)

    # Check for existing skill with same name (case-insensitive) to prevent duplicates
    records = list(profile.skill_records)
    for rec in records:
        if rec.name.strip().lower() == cleaned_name.lower():
            # Update existing rather than creating duplicate
            rec.category = skill_in.category or rec.category
            rec.proficiency = skill_in.proficiency or rec.proficiency
            if skill_in.years_of_experience is not None:
                rec.years_of_experience = skill_in.years_of_experience
            if skill_in.context_description is not None:
                rec.context_description = skill_in.context_description
            if skill_in.supporting_evidence_doc_id is not None:
                rec.supporting_evidence_doc_id = skill_in.supporting_evidence_doc_id
                rec.supporting_evidence_name = evidence_name
                rec.provenance_status = "evidence_uploaded"
            if skill_in.is_core is not None:
                rec.is_core = skill_in.is_core
            
            repo.update_profile(db, current_user.id, ProfileUpdate(skill_records=records), trusted=True)
            return rec

    new_id = f"skill_{uuid.uuid4().hex[:10]}"
    # Never allow the client to claim 'verified'; evidence upload is the strongest client-side state.
    if skill_in.supporting_evidence_doc_id:
        prov = "evidence_uploaded"
    elif skill_in.provenance_status in CLIENT_SKILL_PROVENANCE - {"evidence_uploaded"}:
        prov = skill_in.provenance_status
    else:
        prov = "self_reported"

    new_skill = SkillRecord(
        id=new_id,
        name=cleaned_name,
        category=skill_in.category,
        proficiency=skill_in.proficiency,
        years_of_experience=skill_in.years_of_experience,
        context_description=skill_in.context_description,
        supporting_evidence_doc_id=skill_in.supporting_evidence_doc_id,
        supporting_evidence_name=evidence_name,
        provenance_status=prov,
        is_core=skill_in.is_core,
        created_at=datetime.now(timezone.utc).isoformat()
    )
    records.append(new_skill)
    repo.update_profile(db, current_user.id, ProfileUpdate(skill_records=records), trusted=True)
    return new_skill

@router.put("/skills/{skill_id}", response_model=SkillRecord)
def update_skill(
    skill_id: str,
    skill_update: SkillUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    
    records = list(profile.skill_records)
    target_idx = next((i for i, r in enumerate(records) if r.id == skill_id), None)
    if target_idx is None:
        raise HTTPException(status_code=404, detail="Skill not found.")
    
    current_record = records[target_idx]
    evidence_name = _validate_skill_fields(db, current_user.id, skill_update)
    if skill_update.name is not None:
        cleaned = skill_update.name.strip()
        if cleaned:
            current_record.name = cleaned
    if skill_update.category is not None:
        current_record.category = skill_update.category
    if skill_update.proficiency is not None:
        current_record.proficiency = skill_update.proficiency
    if skill_update.years_of_experience is not None:
        current_record.years_of_experience = skill_update.years_of_experience
    if skill_update.context_description is not None:
        current_record.context_description = skill_update.context_description
    if skill_update.supporting_evidence_doc_id is not None:
        current_record.supporting_evidence_doc_id = skill_update.supporting_evidence_doc_id or None
        current_record.supporting_evidence_name = evidence_name
        current_record.provenance_status = "evidence_uploaded" if evidence_name else "self_reported"
    if skill_update.provenance_status is not None:
        requested = skill_update.provenance_status
        if requested not in CLIENT_SKILL_PROVENANCE:
            raise HTTPException(status_code=422, detail="Provenance can only be self_reported, evidence_uploaded, pending_confirmation or rejected.")
        if requested == "evidence_uploaded" and not current_record.supporting_evidence_doc_id:
            requested = "self_reported"
        if current_record.supporting_evidence_doc_id and requested == "self_reported":
            requested = "evidence_uploaded"
        current_record.provenance_status = requested
    if skill_update.is_core is not None:
        current_record.is_core = skill_update.is_core

    records[target_idx] = current_record
    repo.update_profile(db, current_user.id, ProfileUpdate(skill_records=records), trusted=True)
    return current_record

@router.delete("/skills/{skill_id}")
def delete_skill(
    skill_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    
    target = next((r for r in profile.skill_records if r.id == skill_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Skill not found.")
    
    remaining_records = [r for r in profile.skill_records if r.id != skill_id]
    # Also clean up from legacy string skills if present
    remaining_strings = [s for s in profile.skills if s.strip().lower() != target.name.strip().lower()]
    
    repo.update_profile(db, current_user.id, ProfileUpdate(skill_records=remaining_records, skills=remaining_strings), trusted=True)
    return {"status": "success", "message": f"Skill '{target.name}' deleted successfully."}


# ─── Social Profile Intelligence Endpoints (Issue 7) ─────────────────────────

SUPPORTED_PLATFORMS = {
    "LinkedIn", "GitHub", "X", "PersonalWebsite", "Behance",
    "Dribbble", "Kaggle", "GoogleScholar", "ResearchGate", "Other"
}

def _get_social_profiles(profile: FullProfile) -> list[SocialProfileLink]:
    return list(profile.social_profiles)

def _save_social_profiles(db, user_id: str, records: list[SocialProfileLink]):
    repo.update_profile(db, user_id, ProfileUpdate(social_profiles=records), trusted=True)

@router.get("/social-profiles", response_model=list[SocialProfileLink])
def list_social_profiles(
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Return all social/professional profile links for the current user."""
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return _get_social_profiles(profile)

@router.post("/social-profiles", response_model=SocialProfileLink, status_code=201)
def add_social_profile(
    payload: SocialProfileCreate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Add a new social/professional profile link. State starts as 'link_added'; analysis requires separate consent."""
    if payload.platform not in SUPPORTED_PLATFORMS:
        raise HTTPException(status_code=422, detail=f"Unsupported platform '{payload.platform}'.")
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    records = _get_social_profiles(profile)

    new_link = SocialProfileLink(
        id=f"sp_{uuid.uuid4().hex[:12]}",
        platform=payload.platform,
        url=payload.url,
        username=payload.username,
        display_label=payload.display_label,
        connection_state="link_added",
        consent_given=False,
        consent_given_at=None,
        last_analysed_at=None,
        insights=[],
        added_at=datetime.now(timezone.utc).isoformat()
    )
    records.append(new_link)
    _save_social_profiles(db, current_user.id, records)
    return new_link

@router.put("/social-profiles/{profile_id}", response_model=SocialProfileLink)
def update_social_profile(
    profile_id: str,
    payload: SocialProfileUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update metadata of a social profile link. Tenant-isolated."""
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    records = _get_social_profiles(profile)
    idx = next((i for i, r in enumerate(records) if r.id == profile_id), None)
    if idx is None:
        raise HTTPException(status_code=404, detail="Social profile not found.")

    link = records[idx]
    if payload.url is not None:
        link.url = payload.url
    if payload.username is not None:
        link.username = payload.username
    if payload.display_label is not None:
        link.display_label = payload.display_label
    if payload.connection_state is not None:
        # Only allow valid state transitions via this endpoint (not auto-verified)
        ALLOWED_STATES = {"link_added", "unavailable", "disconnected"}
        if payload.connection_state not in ALLOWED_STATES:
            raise HTTPException(status_code=422, detail=f"State '{payload.connection_state}' cannot be set directly. Use the consent endpoint.")
        link.connection_state = payload.connection_state

    records[idx] = link
    _save_social_profiles(db, current_user.id, records)
    return link

@router.delete("/social-profiles/{profile_id}")
def delete_social_profile(
    profile_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Remove a social profile link and all its insights. Tenant-isolated."""
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    records = _get_social_profiles(profile)
    target = next((r for r in records if r.id == profile_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Social profile not found.")

    remaining = [r for r in records if r.id != profile_id]
    _save_social_profiles(db, current_user.id, remaining)
    return {"status": "success", "message": f"Profile link for {target.platform} removed and all associated insights deleted."}

@router.post("/social-profiles/{profile_id}/consent", response_model=dict)
def grant_social_consent(
    profile_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Record the user's explicit consent to analyse a social profile.
    Sets state to 'awaiting_permission'.
    Does NOT fabricate analysis results or claim live OAuth is in place.
    Real analysis requires platform API credentials to be configured separately.
    """
    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    records = _get_social_profiles(profile)
    idx = next((i for i, r in enumerate(records) if r.id == profile_id), None)
    if idx is None:
        raise HTTPException(status_code=404, detail="Social profile not found.")

    link = records[idx]
    link.consent_given = True
    link.consent_given_at = datetime.now(timezone.utc).isoformat()
    link.connection_state = "awaiting_permission"

    records[idx] = link
    _save_social_profiles(db, current_user.id, records)

    return {
        "status": "consent_recorded",
        "profile_id": profile_id,
        "platform": link.platform,
        "connection_state": "awaiting_permission",
        "message": (
            f"Your consent to analyse your {link.platform} profile has been recorded. "
            "Full analysis requires platform API credentials. Connect via OAuth or upload a "
            "profile export when the feature becomes available."
        ),
        "next_steps": [
            "Upload a profile export (e.g. LinkedIn data export) when the import feature is live.",
            "Connect via OAuth when platform credentials are configured.",
            "Your consent is stored and will be used automatically when the connection is established."
        ]
    }

@router.put("/social-profiles/{profile_id}/insights/{insight_id}", response_model=dict)
def update_social_insight(
    profile_id: str,
    insight_id: str,
    payload: SocialInsightUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Confirm, reject or edit a social insight.
    provenance_status may only be set to 'user_confirmed' or 'rejected'.
    'verified' status is never set automatically.
    """
    if payload.provenance_status and payload.provenance_status not in {"user_confirmed", "rejected"}:
        raise HTTPException(
            status_code=422,
            detail="provenance_status may only be set to 'user_confirmed' or 'rejected'."
        )

    profile = repo.get_full_profile(db, current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    records = _get_social_profiles(profile)
    p_idx = next((i for i, r in enumerate(records) if r.id == profile_id), None)
    if p_idx is None:
        raise HTTPException(status_code=404, detail="Social profile not found.")

    link = records[p_idx]
    insights = list(link.insights)
    i_idx = next((i for i, ins in enumerate(insights) if ins.get("id") == insight_id), None)
    if i_idx is None:
        raise HTTPException(status_code=404, detail="Insight not found.")

    insight = dict(insights[i_idx])
    if payload.provenance_status is not None:
        insight["provenance_status"] = payload.provenance_status
    if payload.user_confirmed is not None:
        insight["user_confirmed"] = payload.user_confirmed
    if payload.user_edited_value is not None:
        insight["user_edited_value"] = payload.user_edited_value

    insights[i_idx] = insight
    link.insights = insights
    records[p_idx] = link
    _save_social_profiles(db, current_user.id, records)
    return {"status": "success", "insight": insight}
