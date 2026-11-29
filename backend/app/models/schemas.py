import re
from datetime import datetime, timezone
from typing import Any, Literal, Optional
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

USERNAME_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9_.-]{1,28}[a-z0-9])$")
MAX_URL_LENGTH = 2048


def validate_http_url(value: Optional[str]) -> Optional[str]:
    """Accept only absolute http(s) URLs so user links can never become javascript:/data: links."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_URL_LENGTH:
        raise ValueError("URL is too long.")
    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc or any(c.isspace() for c in cleaned):
        raise ValueError("URL must be an absolute http:// or https:// address.")
    return cleaned


def normalize_username(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if not USERNAME_PATTERN.fullmatch(cleaned):
        raise ValueError(
            "Username must be 3-30 characters using letters, numbers, '.', '_' or '-', "
            "and must start and end with a letter or number."
        )
    return cleaned


def validate_password_bytes(value: str) -> str:
    # bcrypt only uses the first 72 bytes and bcrypt>=5 rejects longer input outright.
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes.")
    return value

# Auth Schemas
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, description="Password must be at least 8 characters")
    full_name: str = Field(..., min_length=2, max_length=120)
    display_name: Optional[str] = Field(None, max_length=80)
    username: Optional[str] = None

    _username = field_validator("username")(normalize_username)
    _password = field_validator("password")(validate_password_bytes)

    @field_validator("full_name")
    @classmethod
    def _strip_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

class UserLogin(BaseModel):
    email_or_username: str = Field(..., min_length=1, max_length=320)
    password: str = Field(..., min_length=1, max_length=256)

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8)

    _password = field_validator("new_password")(validate_password_bytes)

class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=80)
    username: Optional[str] = None
    full_name: Optional[str] = Field(None, max_length=120)
    avatar_url: Optional[str] = None

    _username = field_validator("username")(normalize_username)
    _avatar = field_validator("avatar_url")(validate_http_url)

class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    display_name: Optional[str] = None
    username: Optional[str] = None
    is_active: bool
    avatar_url: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Location Preferences
class LocationItem(BaseModel):
    country: str
    region: Optional[str] = None
    city: Optional[str] = None

class InternshipPreferences(BaseModel):
    # Defaults are deliberately empty: preferences are only ever what the user saved.
    # (Earlier versions pre-filled cities, industries and an availability date, which
    # then appeared in match scores and application forms as if the user had chosen them.)
    locations: list[LocationItem] = []
    preferred_countries: list[str] = []
    preferred_regions: list[str] = []
    preferred_cities: list[str] = []
    allow_remote: bool = True
    allow_hybrid: bool = True
    allow_onsite: bool = True
    willing_to_relocate: bool = False
    open_to_international: bool = False
    preferred_industries: list[str] = []
    preferred_roles: list[str] = []
    preferred_duration: str = ""
    availability_start: str = ""
    compensation_preference: str = ""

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
    institution_type: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
    faculty: Optional[str] = None
    department: Optional[str] = None
    course: str
    degree_type: Optional[str] = None
    level: Optional[str] = None
    matriculation_year: Optional[str] = None
    start_year: Optional[str] = None
    graduation_year: Optional[str] = None
    gpa: Optional[str] = None
    grading_scale: Optional[str] = None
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

    @field_validator("url")
    @classmethod
    def _url(cls, value: str) -> str:
        cleaned = validate_http_url(value)
        if not cleaned:
            raise ValueError("A profile URL is required.")
        return cleaned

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

    _urls = field_validator("project_url", "repo_url")(validate_http_url)

class CertificationRecord(BaseModel):
    id: str
    name: str
    issuer: str
    issue_date: str
    expiration_date: Optional[str] = None
    credential_id: Optional[str] = None
    credential_url: Optional[str] = None
    provenance: str = "self_reported"

    _urls = field_validator("credential_url")(validate_http_url)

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

    @field_validator("url")
    @classmethod
    def _url(cls, value: str) -> str:
        cleaned = validate_http_url(value)
        if not cleaned:
            raise ValueError("A profile URL is required.")
        return cleaned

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
    platform: str = Field(..., min_length=1, max_length=40)
    url: str
    username: Optional[str] = Field(None, max_length=120)
    display_label: Optional[str] = Field(None, max_length=120)

    @field_validator("url")
    @classmethod
    def _url(cls, value: str) -> str:
        cleaned = validate_http_url(value)
        if not cleaned:
            raise ValueError("A profile URL is required.")
        return cleaned

class SocialProfileUpdate(BaseModel):
    url: Optional[str] = None
    username: Optional[str] = Field(None, max_length=120)
    display_label: Optional[str] = Field(None, max_length=120)
    connection_state: Optional[str] = None
    consent_given: Optional[bool] = None

    _url = field_validator("url")(validate_http_url)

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
    # No identity defaults: values appear only when the user has saved them.
    nationality: Optional[str] = None
    state_of_origin: Optional[str] = None
    lga_of_origin: Optional[str] = None
    state_of_residence: Optional[str] = None
    lga_of_residence: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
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
        names: list[str] = []
        seen: set[str] = set()
        for name in [*self.skills, *(sr.name for sr in self.skill_records)]:
            key = " ".join(str(name or "").lower().split())
            if key and key not in seen:
                seen.add(key)
                names.append(str(name).strip())
        return names

# Personal identity fields persisted in DBProfile.personal_details_data.
PERSONAL_DETAIL_FIELDS = (
    "first_name", "middle_name", "surname", "alternative_email", "whatsapp_number",
    "nationality", "state_of_origin", "lga_of_origin", "state_of_residence",
    "lga_of_residence", "career_goals",
)

class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, max_length=120)
    display_name: Optional[str] = Field(None, max_length=80)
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
    onboarding_step: Optional[int] = Field(None, ge=1, le=50)

    _username = field_validator("username")(normalize_username)

    @field_validator(
        "headline", "phone", "whatsapp_number", "alternative_email", "nationality",
        "state_of_origin", "lga_of_origin", "state_of_residence", "lga_of_residence",
        "country", "region", "city", "first_name", "middle_name", "surname",
    )
    @classmethod
    def _short_text(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and len(value) > 300:
            raise ValueError("Value is too long (maximum 300 characters).")
        return value

    @field_validator("bio", "career_goals")
    @classmethod
    def _long_text(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and len(value) > 5000:
            raise ValueError("Value is too long (maximum 5000 characters).")
        return value

# Opportunity & Application Form Assistance Schemas
class Opportunity(BaseModel):
    id: str
    title: str
    organization: str
    department: Optional[str] = None
    location: str
    country: str = "Not specified by source"
    is_remote: bool = False
    industry: str = "Not specified by source"
    category: str = "Opportunity"
    employment_type: str = "Not specified by source"
    duration: Optional[str] = None
    compensation: Optional[str] = None
    publication_date: Optional[str] = None  # Format: YYYY-MM-DD
    deadline: str = "Not provided by source"
    url: str
    description: str
    requirements: list[str] = []
    preferred_skills: list[str] = []
    source: str = "External source (unverified)"
    source_type: str = "External job board"
    eligible_levels: list[str] = []
    discovery_metadata: Optional[dict] = None
    status: str = "active"
    verified: bool = False
    discovered_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class MatchFactor(BaseModel):
    factor: Literal["skills", "education", "location", "industry"]
    weight: int
    assessed: bool
    score: float = Field(..., ge=0.0, le=1.0)
    points: float
    detail: str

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
    factors: list[MatchFactor] = []
    data_coverage_percentage: int = 0
    eligibility_disclaimer: str = (
        "This is a profile-to-listing comparison, not an eligibility decision. "
        "Only the employer can confirm eligibility."
    )
    computed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class ApplicationFormField(BaseModel):
    field_name: str
    field_label: str
    prefilled_value: str
    source_provenance: str
    is_required: bool = True
    is_missing: bool = False
    input_type: Literal["text", "email", "tel", "url", "year", "date", "textarea"] = "text"

class FormPrepResult(BaseModel):
    opportunity_id: str
    opportunity_title: str
    organization: str
    mapped_fields: list[ApplicationFormField]
    completeness_percentage: int

class ApplicationAnswer(BaseModel):
    question: str = Field(..., max_length=2000)
    answer: str = Field(..., max_length=10000)

USER_SETTABLE_DRAFT_STATUSES = {"Saved", "Preparing", "Missing information", "Ready for review"}
POST_SUBMISSION_STATUSES = {"Interview", "Assessment", "Rejected", "Accepted"}

class ApplicationUpdate(BaseModel):
    """Fields a user may edit. Approval and submission state are server-controlled."""
    model_config = ConfigDict(extra="forbid")

    cover_letter: Optional[str] = Field(None, max_length=20000)
    answers: Optional[list[ApplicationAnswer]] = Field(None, max_length=50)
    cv_version: Optional[str] = Field(None, max_length=200)
    attached_document_ids: Optional[list[str]] = Field(None, max_length=20)
    notes: Optional[str] = Field(None, max_length=10000)
    interview_date: Optional[str] = Field(None, max_length=40)
    checklist: Optional[dict[str, bool]] = None
    status: Optional[str] = Field(None, max_length=40)
    # The application form's field values (field_name -> value), edited by the user or
    # filled from their profile. Covered by the approval hash.
    form_fields: Optional[dict[str, str]] = Field(None, max_length=40)

class ApprovalRequest(BaseModel):
    confirmed: bool
    # The hash of the content the user reviewed. Approval is refused if the stored
    # application changed since the user loaded it (concurrent edit / stale tab).
    content_hash: str = Field(..., min_length=64, max_length=64)

class SuggestAnswerRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    opportunity_id: Optional[str] = Field(None, max_length=200)
    # Accepted for backward compatibility; only display fields are read.
    opportunity: Optional[dict[str, Any]] = None

class GenerateSummaryRequest(BaseModel):
    tone: str = Field("balanced", max_length=40)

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
    form_fields: dict[str, str] = {}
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
    submission_method: Optional[str] = None
    opportunity_url: Optional[str] = None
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
    approver_ip: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class DocumentOut(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    document_type: str
    provenance: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
