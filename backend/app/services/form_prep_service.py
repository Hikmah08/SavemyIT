import re
from datetime import date

from app.models.schemas import FullProfile, Opportunity, FormPrepResult, ApplicationFormField

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9 ()\-]{7,20}$")
URL_RE = re.compile(r"^https?://[^\s]+\.[^\s]+$", re.IGNORECASE)
MAX_FIELD_LENGTH = 2000


# Every field the application form supports, with its input type (kept in step with
# prepare_application_form below; a test checks they match).
FORM_FIELD_TYPES: dict[str, str] = {
    "full_name": "text", "email": "email", "phone": "tel", "nationality": "text",
    "state_of_origin": "text", "location": "text", "institution": "text", "faculty": "text",
    "department": "text", "course": "text", "current_level": "text", "graduation_year": "year",
    "cgpa": "text", "skills": "textarea", "experience": "textarea", "linkedin_url": "url",
    "github_portfolio": "url", "availability": "date",
}


def validate_form_fields(values: dict[str, str]) -> dict[str, str]:
    """Return {field_name: error} for unknown fields or values that fail their type."""
    errors: dict[str, str] = {}
    for name, value in values.items():
        input_type = FORM_FIELD_TYPES.get(name)
        if input_type is None:
            errors[name] = "Unknown form field."
            continue
        problem = validate_form_value(input_type, value)
        if problem:
            errors[name] = problem
    return errors


def validate_form_value(input_type: str, value: str) -> str | None:
    """Return an error message when a non-empty value does not fit its field type."""
    value = (value or "").strip()
    if not value:
        return None
    if len(value) > MAX_FIELD_LENGTH:
        return "Too long (maximum 2000 characters)."
    if input_type == "email" and not EMAIL_RE.match(value):
        return "Enter a valid email address."
    if input_type == "tel" and not PHONE_RE.match(value):
        return "Enter a phone number using digits, spaces, +, - or brackets."
    if input_type == "url" and not URL_RE.match(value):
        return "Enter a full link starting with http:// or https://."
    if input_type == "year":
        if not re.fullmatch(r"\d{4}", value) or not 1950 <= int(value) <= date.today().year + 10:
            return "Enter a four-digit year."
    if input_type == "date":
        try:
            date.fromisoformat(value)
        except ValueError:
            return "Enter a date as YYYY-MM-DD."
    return None

class FormPreparationService:
    @staticmethod
    def prepare_application_form(profile: FullProfile, opportunity: Opportunity) -> FormPrepResult:
        """
        Maps the user's saved professional identity into standard
        internship application form fields with strict provenance tracking.
        Never fabricates values. Clearly identifies missing fields.
        """
        edu = profile.education[0] if profile.education else None
        fields: list[ApplicationFormField] = []

        def add_field(
            name: str, label: str, value: str | None, provenance: str, required: bool = True,
            input_type: str = "text",
        ):
            val_clean = (value or "").strip()
            fields.append(ApplicationFormField(
                field_name=name,
                field_label=label,
                prefilled_value=val_clean,
                source_provenance=provenance if val_clean else "Missing from Profile",
                is_required=required,
                is_missing=not bool(val_clean) and required,
                input_type=input_type,
            ))

        # Personal details mapping
        add_field("full_name", "Full Legal Name", profile.full_name, "Personal Profile")
        add_field("email", "Primary Email Address", profile.email, "Account Credentials", input_type="email")
        add_field("phone", "Telephone / WhatsApp", profile.phone or profile.whatsapp_number, "Contact Details", input_type="tel")
        add_field("nationality", "Nationality", profile.nationality, "Identity Information")
        add_field("state_of_origin", "State of Origin", profile.state_of_origin, "Identity Information", required=False)
        residence = ", ".join(
            part for part in (profile.city, profile.state_of_residence or profile.region, profile.country) if part
        )
        add_field("location", "Current Residence City & Country", residence, "Residential Info")

        # Academic credentials mapping
        add_field("institution", "Tertiary Institution / University", edu.institution if edu else None, "Academic Qualifications")
        add_field("faculty", "Faculty / College", edu.faculty if edu else None, "Academic Qualifications", required=False)
        add_field("department", "Department", edu.department if edu else None, "Academic Qualifications", required=False)
        add_field("course", "Degree / Programme of Study", edu.course if edu else None, "Academic Qualifications")
        add_field("current_level", "Current Academic Level", edu.level if edu else None, "Academic Qualifications")
        add_field("graduation_year", "Expected Graduation Year", edu.graduation_year if edu else None, "Academic Qualifications", input_type="year")
        add_field("cgpa", "Current GPA / Grade", edu.gpa if edu else None, "Academic Qualifications", required=False)

        # Technical & Career mapping
        all_skill_names = profile.get_skill_names()
        skills_str = ", ".join(all_skill_names) if all_skill_names else ""
        add_field("skills", "Core Skills & Competencies", skills_str, "Profile Skills (self-reported unless evidence attached)", input_type="textarea")

        # Most recent experience, quoted exactly as saved (never summarised or embellished).
        latest = max(profile.experience, key=lambda e: e.start_date or "", default=None)
        experience_str = None
        if latest:
            period = f"{latest.start_date} – {'present' if latest.is_current else (latest.end_date or 'not stated')}"
            experience_str = f"{latest.role} at {latest.organization} ({period})"
        add_field("experience", "Most Recent Experience", experience_str, "Work Experience", required=False, input_type="textarea")

        # Links mapping
        gh = next((l.url for l in profile.links if "github" in l.platform.lower()), None)
        li = next((l.url for l in profile.links if "linkedin" in l.platform.lower()), None)
        add_field("linkedin_url", "LinkedIn Profile URL", li, "Professional Links", required=False, input_type="url")
        add_field("github_portfolio", "GitHub / Portfolio URL", gh, "Professional Links", required=False, input_type="url")

        # Availability
        add_field("availability", "Earliest Internship Availability", profile.preferences.availability_start, "Internship Preferences", input_type="date")

        # Calculate completeness
        required_fields = [f for f in fields if f.is_required]
        filled_required = [f for f in required_fields if not f.is_missing]
        pct = int((len(filled_required) / len(required_fields) * 100)) if required_fields else 100

        return FormPrepResult(
            opportunity_id=opportunity.id,
            opportunity_title=opportunity.title,
            organization=opportunity.organization,
            mapped_fields=fields,
            completeness_percentage=pct
        )
