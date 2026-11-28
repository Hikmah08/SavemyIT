from app.models.schemas import FullProfile, Opportunity, FormPrepResult, ApplicationFormField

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

        def add_field(name: str, label: str, value: str | None, provenance: str, required: bool = True):
            val_clean = (value or "").strip()
            fields.append(ApplicationFormField(
                field_name=name,
                field_label=label,
                prefilled_value=val_clean,
                source_provenance=provenance if val_clean else "Missing from Profile",
                is_required=required,
                is_missing=not bool(val_clean) and required
            ))

        # Personal details mapping
        add_field("full_name", "Full Legal Name", profile.full_name, "Personal Profile")
        add_field("email", "Primary Email Address", profile.email, "Account Credentials")
        add_field("phone", "Telephone / WhatsApp", profile.phone or profile.whatsapp_number, "Contact Details")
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
        add_field("graduation_year", "Expected Graduation Year", edu.graduation_year if edu else None, "Academic Qualifications")
        add_field("cgpa", "Current GPA / Grade", edu.gpa if edu else None, "Academic Qualifications", required=False)

        # Technical & Career mapping
        all_skill_names = profile.get_skill_names()
        skills_str = ", ".join(all_skill_names) if all_skill_names else ""
        add_field("skills", "Core Skills & Competencies", skills_str, "Profile Skills (self-reported unless evidence attached)")

        # Links mapping
        gh = next((l.url for l in profile.links if "github" in l.platform.lower()), None)
        li = next((l.url for l in profile.links if "linkedin" in l.platform.lower()), None)
        add_field("linkedin_url", "LinkedIn Profile URL", li, "Professional Links", required=False)
        add_field("github_portfolio", "GitHub / Portfolio URL", gh, "Professional Links", required=False)

        # Availability
        add_field("availability", "Earliest Internship Availability", profile.preferences.availability_start, "Internship Preferences")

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
