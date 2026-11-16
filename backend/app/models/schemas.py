from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field

# Auth Schemas
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, description="Password must be at least 8 characters")
    full_name: str = Field(..., min_length=2)
    display_name: Optional[str] = None
    username: Optional[str] = None

class UserLogin(BaseModel):
    email_or_username: str
    password: str

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8)

class VerifyEmailRequest(BaseModel):
    token: str

class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None

class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    display_name: Optional[str] = None
    username: Optional[str] = None
    is_active: bool
    is_verified: bool
    avatar_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# Location Preferences
class LocationItem(BaseModel):
    country: str
    region: Optional[str] = None
    city: Optional[str] = None

class InternshipPreferences(BaseModel):
    locations: list[LocationItem] = [
        LocationItem(country="Nigeria", region="Lagos State", city="Lagos"),
        LocationItem(country="United Kingdom", region="Greater London", city="London")
    ]
    preferred_countries: list[str] = ["Nigeria", "United Kingdom"]
    preferred_regions: list[str] = ["Lagos State", "Greater London"]
    preferred_cities: list[str] = ["Lagos", "London", "Abeokuta", "Abuja"]
    allow_remote: bool = True
    allow_hybrid: bool = True
    allow_onsite: bool = True
    willing_to_relocate: bool = True
    open_to_international: bool = True
    preferred_industries: list[str] = [
        "Computer Science and Software Engineering",
        "Accounting and Finance",
        "Agriculture and Agricultural Economics",
        "Medicine, Nursing, Pharmacy and Public Health",
        "Engineering: Civil, Mechanical, Electrical, Chemical and Agricultural",
        "Law"
    ]
    preferred_roles: list[str] = ["Intern / Graduate Trainee"]
    preferred_duration: str = "3-6 Months"
    availability_start: str = "2025-06-01"
    compensation_preference: str = "paid_only"

# Comprehensive Academic & Personal Information
class SkillRecord(BaseModel):
    id: str
    name: str
    category: str = "Technical"  # Technical, Digital, Professional, Soft, Industry-specific, Languages, Other
    proficiency: str = "Intermediate"  # Beginner, Intermediate, Advanced, Expert
    years_of_experience: Optional[float] = None
    context_description: Optional[str] = None
    supporting_evidence_doc_id: Optional[str] = None
    supporting_evidence_name: Optional[str] = None
    provenance_status: str = "self_reported"  # self_reported, evidence_uploaded, verified, pending_confirmation, rejected
    is_core: bool = False
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class SkillCreate(BaseModel):
    name: str
    category: str = "Technical"
    proficiency: str = "Intermediate"
    years_of_experience: Optional[float] = None
    context_description: Optional[str] = None
    supporting_evidence_doc_id: Optional[str] = None
    supporting_evidence_name: Optional[str] = None
    provenance_status: str = "self_reported"
    is_core: bool = False

class SkillUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    proficiency: Optional[str] = None
    years_of_experience: Optional[float] = None
    context_description: Optional[str] = None
    supporting_evidence_doc_id: Optional[str] = None
    supporting_evidence_name: Optional[str] = None
    provenance_status: Optional[str] = None
    is_core: Optional[bool] = None

class EducationRecord(BaseModel):
    id: str
    institution: str
    institution_type: str = "University"
    country: Optional[str] = "Nigeria"
    region: Optional[str] = None
    city: Optional[str] = None
    faculty: Optional[str] = None
    department: Optional[str] = None
    course: str
    degree_type: str = "BSc"
    level: str = "Undergraduate (Penultimate)"
    matriculation_year: Optional[str] = None
    start_year: str = "2022"
    graduation_year: str = "2026"
    gpa: Optional[str] = "4.5 / 5.0"
    grading_scale: Optional[str] = "5.0"
    academic_achievements: list[str] = []
    modules: list[str] = []
    evidence_document_id: Optional[str] = None
    evidence_document_name: Optional[str] = None
    evidence_status: str = "self_reported"  # self_reported, evidence_uploaded, verified
    is_verified: bool = False
    provenance: str = "self_reported"

class SocialLink(BaseModel):
    platform: str  # LinkedIn, GitHub, X / Twitter, Personal Website, Portfolio, Behance, Google Scholar, ResearchGate
    url: str
    username: Optional[str] = None
    headline_or_bio: Optional[str] = None
    description: Optional[str] = None
    verified: bool = False

# Reusable Form Information Vault
class ReusableFormVault(BaseModel):
    tell_me_about_yourself: str = ""
    why_interested_default: str = ""
    why_should_we_select_you: str = ""
    career_aspirations: str = ""
    strengths: str = ""
    weaknesses: str = ""
    leadership_example: str = ""
    teamwork_example: str = ""
    problem_solving_example: str = ""
    availability: str = "Immediately available for 3-6 months"
    preferred_work_arrangement: str = "Flexible (Hybrid / Remote / On-site)"

# CV Builder & Versioning
class CVSection(BaseModel):
    section_name: str
    content: Any

class CVVersion(BaseModel):
    id: str
    user_id: str
    title: str  # e.g. "General Professional CV", "Tailored: PwC Audit Intern"
    version_type: str = "general"  # general, tailored
    target_opportunity_id: Optional[str] = None
    target_opportunity_title: Optional[str] = None
    summary: str = ""
    skills: list[str] = []
    experience: list[dict[str, Any]] = []
    projects: list[dict[str, Any]] = []
    education: list[dict[str, Any]] = []
    provenance_notes: list[str] = []
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class WorkExperience(BaseModel):
    id: str
    organization: str
    role: str
    experience_type: str = "Internship"
    start_date: str
    end_date: Optional[str] = None
    is_current: bool = False
    description: str = ""
    responsibilities: list[str] = []
    achievements: list[str] = []
    provenance: str = "self_reported"

class ProjectRecord(BaseModel):
    id: str
    title: str
    description: str
    role: str = "Lead Developer / Researcher"
    technologies: list[str] = []
    project_url: Optional[str] = None
    repo_url: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    outcomes: Optional[str] = None
    provenance: str = "self_reported"

class CertificationRecord(BaseModel):
    id: str
    name: str
    issuer: str
    issue_date: str
    expiration_date: Optional[str] = None
    credential_id: Optional[str] = None
    credential_url: Optional[str] = None
    provenance: str = "self_reported"

# Expanded Full Profile
# ─── Social Profile Intelligence (Issue 7) ───────────────────────────────────

class SocialProfileLink(BaseModel):
    """Represents a user-added social/professional profile URL with consent tracking."""
    id: str
    platform: str  # LinkedIn, GitHub, X, PersonalWebsite, Behance, Dribbble, Kaggle, GoogleScholar, ResearchGate, Other
    url: str
    username: Optional[str] = None
    display_label: Optional[str] = None
    # connection_state machine:
    # link_added → awaiting_permission → connected → analysis_complete
    # or: expired | unavailable | disconnected
    connection_state: str = "link_added"
    consent_given: bool = False
    consent_given_at: Optional[str] = None
    last_analysed_at: Optional[str] = None
    insights: list[dict] = []
    added_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class SocialInsight(BaseModel):
    """An insight extracted from a social profile, with full provenance tracking."""
    id: str
    source_platform: str
    source_url: str
    original_post_url: Optional[str] = None
    extracted_claim: str
    claim_type: str  # skill, project, achievement, experience, interest
    confidence: float = 0.0
    provenance_status: str = "imported_awaiting_confirmation"  # imported_awaiting_confirmation, user_confirmed, rejected
    date_retrieved: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    date_published: Optional[str] = None
    user_confirmed: bool = False
    user_edited_value: Optional[str] = None

class SocialProfileCreate(BaseModel):
    platform: str
    url: str
    username: Optional[str] = None
    display_label: Optional[str] = None

class SocialProfileUpdate(BaseModel):
    url: Optional[str] = None
    username: Optional[str] = None
    display_label: Optional[str] = None
    connection_state: Optional[str] = None
    consent_given: Optional[bool] = None

class SocialInsightUpdate(BaseModel):
    provenance_status: Optional[str] = None  # only "user_confirmed" or "rejected" allowed
    user_confirmed: Optional[bool] = None
    user_edited_value: Optional[str] = None

# ─── Full Profile ─────────────────────────────────────────────────────────────

class FullProfile(BaseModel):
    id: str
    user_id: str
    full_name: str
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    surname: Optional[str] = None
    display_name: Optional[str] = None
    username: Optional[str] = None
    email: str
    alternative_email: Optional[str] = None
    phone: Optional[str] = None
    whatsapp_number: Optional[str] = None
    nationality: Optional[str] = "Nigerian"
    state_of_origin: Optional[str] = None
    lga_of_origin: Optional[str] = None
    state_of_residence: Optional[str] = "Lagos State"
    lga_of_residence: Optional[str] = "Ikeja"
    country: Optional[str] = "Nigeria"
    region: Optional[str] = "Lagos State"
    city: Optional[str] = "Lagos"
    headline: Optional[str] = None
    bio: Optional[str] = None
    career_goals: Optional[str] = None
    
    education: list[EducationRecord] = []
    skills: list[str] = []
    skill_records: list[SkillRecord] = []
    experience: list[WorkExperience] = []
    projects: list[ProjectRecord] = []
    certifications: list[CertificationRecord] = []
    achievements: list[str] = []
    links: list[SocialLink] = []
    social_profiles: list[SocialProfileLink] = []
    reusable_vault: ReusableFormVault = Field(default_factory=ReusableFormVault)
    preferences: InternshipPreferences = Field(default_factory=InternshipPreferences)
    onboarding_completed: bool = False
    onboarding_step: int = 1

    def get_skill_names(self) -> list[str]:
        names = list(self.skills)
        for sr in self.skill_records:
            if sr.name and sr.name not in names:
                names.append(sr.name)
        return names

class ProfileUpdate(BaseModel):
    display_name: Optional[str] = None
    username: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    surname: Optional[str] = None
    headline: Optional[str] = None
    phone: Optional[str] = None
    whatsapp_number: Optional[str] = None
    alternative_email: Optional[str] = None
    nationality: Optional[str] = None
    state_of_origin: Optional[str] = None
    lga_of_origin: Optional[str] = None
    state_of_residence: Optional[str] = None
    lga_of_residence: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
    bio: Optional[str] = None
    career_goals: Optional[str] = None
    education: Optional[list[EducationRecord]] = None
    skills: Optional[list[str]] = None
    skill_records: Optional[list[SkillRecord]] = None
    experience: Optional[list[WorkExperience]] = None
    projects: Optional[list[ProjectRecord]] = None
    certifications: Optional[list[CertificationRecord]] = None
    achievements: Optional[list[str]] = None
    links: Optional[list[SocialLink]] = None
    social_profiles: Optional[list[SocialProfileLink]] = None
    reusable_vault: Optional[ReusableFormVault] = None
    preferences: Optional[InternshipPreferences] = None
    onboarding_completed: Optional[bool] = None
    onboarding_step: Optional[int] = None

# Opportunity & Application Form Assistance Schemas
class Opportunity(BaseModel):
    id: str
    title: str
    organization: str
    department: Optional[str] = None
    location: str
    country: str = "Nigeria"
    is_remote: bool = False
    industry: str
    category: str = "Internship"  # Internship, Graduate Trainee, Scholarship, Fellowship, Research, SIWES
    employment_type: str = "Internship"
    duration: Optional[str] = None
    compensation: Optional[str] = None
    publication_date: Optional[str] = None  # Format: YYYY-MM-DD
    deadline: str
    url: str
    description: str
    requirements: list[str] = []
    preferred_skills: list[str] = []
    source: str = "Verified Feed"
    source_type: str = "Official Employer"
    eligible_levels: list[str] = []
    discovery_metadata: Optional[dict] = None
    status: str = "active"
    verified: bool = True
    discovered_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class MatchResult(BaseModel):
    opportunity_id: str
    overall_match_percentage: int
    skills_match: list[str]
    missing_skills: list[str]
    education_fit: str
    location_fit: str
    industry_fit: str
    warnings: list[str]
    explanation: str
    recommended_actions: list[str]
    computed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class ApplicationFormField(BaseModel):
    field_name: str
    field_label: str
    prefilled_value: str
    source_provenance: str
    is_required: bool = True
    is_missing: bool = False

class FormPrepResult(BaseModel):
    opportunity_id: str
    opportunity_title: str
    organization: str
    mapped_fields: list[ApplicationFormField]
    completeness_percentage: int

class ApplicationAnswer(BaseModel):
    question: str
    answer: str

class Application(BaseModel):
    id: str
    user_id: str
    opportunity_id: str
    opportunity_title: str
    organization: str
    status: str = "Preparing"  # Saved, Preparing, Missing information, Ready for review, Awaiting approval, Approved, Submitted, Interview, Assessment, Rejected, Accepted, Withdrawn
    cover_letter: str = ""
    cv_version: str = "Standard CV v1"
    cv_recommendations: list[str] = []
    answers: list[ApplicationAnswer] = []
    attached_document_ids: list[str] = []
    checklist: dict[str, bool] = Field(default_factory=lambda: {
        "opportunity_reviewed": True,
        "eligibility_checked": False,
        "profile_completed": False,
        "cv_selected": True,
        "cv_tailored": False,
        "cover_letter_prepared": True,
        "supporting_documents_attached": False,
        "questions_completed": False,
        "deadline_checked": True,
        "final_review_completed": False,
        "user_approval_received": False
    })
    notes: str = ""
    deadline: str = ""
    submission_date: Optional[str] = None
    interview_date: Optional[str] = None
    version: int = 1
    content_hash: Optional[str] = None
    is_approved: bool = False
    approved_hash: Optional[str] = None
    approved_at: Optional[datetime] = None

class ApprovalRecord(BaseModel):
    id: str
    application_id: str
    user_id: str
    application_version: int
    content_hash: str
    user_confirmed: bool = True
    approved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    approver_ip: str = "127.0.0.1"

class DocumentOut(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    document_type: str
    provenance: str
    created_at: datetime

    class Config:
        from_attributes = True
