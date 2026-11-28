import re
from typing import Any

class AIService:
    """
    Deterministic local generation for CV building, tailoring, and application intelligence.
    Enforces strict truthfulness invariants:
    - NEVER fabricates experience, employment history, degrees, GPA, or skills.
    - Operates exclusively on verified user profile facts and uploaded evidence.
    - Does not call an external AI provider.
    """

    @staticmethod
    def is_ai_configured() -> bool:
        return False

    @staticmethod
    def get_provider_name() -> str:
        return "Deterministic Rules Engine (No external AI provider integration)"

    @staticmethod
    def generate_professional_summary(profile: dict[str, Any], tone: str = "balanced") -> dict[str, Any]:
        """
        Summarizes only details explicitly saved in the user's profile.
        """
        headline = profile.get("headline")
        skills = profile.get("skills") or []
        education = profile.get("education") or []
        top_education = education[0] if education else {}
        course = top_education.get("course")
        institution = top_education.get("institution")

        facts = []
        if headline:
            facts.append(str(headline))
        if course and institution:
            facts.append(f"{course} at {institution}")
        elif course:
            facts.append(f"Course of study: {course}")
        elif institution:
            facts.append(f"Institution: {institution}")
        if skills:
            facts.append(f"Profile-listed skills: {', '.join(str(skill) for skill in skills[:5])}")

        summary = (
            ". ".join(facts)
            if facts
            else "Add education, skills, or a professional headline to your profile to generate a profile-based summary."
        )

        return {
            "summary": summary,
            "provider": AIService.get_provider_name(),
            "provenance": ["education", "skills", "headline"],
            "is_truthful": True,
            "verification_note": "Generated only from details saved in your profile; review before use."
        }

    @staticmethod
    def _profile_skill_names(profile: dict[str, Any]) -> list[str]:
        names: list[str] = []
        seen: set[str] = set()
        records = profile.get("skill_records") or []
        for name in [*(profile.get("skills") or []), *(r.get("name") for r in records if isinstance(r, dict))]:
            key = " ".join(str(name or "").lower().split())
            if key and key not in seen:
                seen.add(key)
                names.append(str(name).strip())
        return names

    @staticmethod
    def tailor_cv_for_opportunity(profile: dict[str, Any], opportunity: dict[str, Any]) -> dict[str, Any]:
        """
        Deterministic CV tailoring recommendations for one listing:
        - Compares profile skills with the listing's skill tags by exact (normalised) name
        - Orders saved projects by how many listing skill tags their technologies/description mention
        - Lists employer requirement statements separately for the user to confirm
        - Never adds skills, credentials or achievements that are not in the profile
        """
        def norm(value: Any) -> str:
            return " ".join(str(value or "").lower().split())

        def mentions(text: str, phrase: str) -> bool:
            phrase = norm(phrase)
            return bool(phrase) and re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", norm(text)) is not None

        listing_skills = [s for s in dict.fromkeys(opportunity.get("preferred_skills") or []) if norm(s)]
        requirements = [r for r in (opportunity.get("requirements") or []) if norm(r)]
        user_skills = AIService._profile_skill_names(profile)
        user_skill_keys = {norm(s) for s in user_skills}

        matched_skills = [s for s in listing_skills if norm(s) in user_skill_keys]
        missing_skills = [s for s in listing_skills if norm(s) not in user_skill_keys]

        prioritized_projects = []
        for p in profile.get("projects") or []:
            text = " ".join([str(p.get("title") or ""), str(p.get("description") or ""), *map(str, p.get("technologies") or [])])
            hits = [s for s in listing_skills if mentions(text, s)]
            prioritized_projects.append({
                **p,
                "relevance_score": len(hits),
                "relevance_rationale": (
                    f"Mentions listing skill tags: {', '.join(hits)}." if hits
                    else "Does not mention any of the listing's skill tags."
                ),
            })
        prioritized_projects.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

        summary_result = AIService.generate_professional_summary(profile, tone="balanced")
        tailored_summary = (
            f"{summary_result['summary']} Targeted for the {opportunity.get('title')} role at "
            f"{opportunity.get('organization')}."
        )
        if matched_skills:
            tailored_summary += f" Profile-listed matching skills: {', '.join(matched_skills[:3])}."

        return {
            "opportunity_id": opportunity.get("id"),
            "opportunity_title": opportunity.get("title"),
            "organization": opportunity.get("organization"),
            "tailored_summary": tailored_summary,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "employer_requirements_to_confirm": requirements,
            "prioritized_projects": prioritized_projects,
            "ats_readability_tips": [
                "Position matched skills near the top of the skills section.",
                "List coursework or projects only where they genuinely relate to the listing.",
                "Use standard reverse-chronological order and clear section headings."
            ],
            "unverified_recommendations": [
                "Only if you genuinely have exposure to these, add evidence such as coursework or a certificate: "
                + ", ".join(missing_skills[:3]) + "."
            ] if missing_skills else [],
            "provider": AIService.get_provider_name(),
            "truthfulness_seal": "Uses saved profile details and opportunity context only; no unsupported credentials or skills were generated."
        }

    @staticmethod
    def generate_question_response(question: str, profile: dict[str, Any], opportunity: dict[str, Any]) -> dict[str, Any]:
        """
        Drafts a tailored answer to an application question using user's saved vault/profile info.
        """
        q_lower = question.lower()
        vault = profile.get("reusable_vault") or {}
        org = opportunity.get("organization") or "the organization"
        role = opportunity.get("title") or "the position"

        suggested_answer = ""
        provenance = "User Input Required"

        if "about yourself" in q_lower:
            if vault.get("tell_me_about_yourself"):
                suggested_answer = vault["tell_me_about_yourself"]
                provenance = "Reusable Application Vault"
            else:
                summary = AIService.generate_professional_summary(profile)["summary"]
                suggested_answer = summary
                provenance = "Saved Profile Details"
        elif "why" in q_lower and ("interested" in q_lower or "join" in q_lower or "apply" in q_lower):
            if vault.get("why_interested_default"):
                suggested_answer = vault["why_interested_default"]
                provenance = "Reusable Application Vault"
            else:
                suggested_answer = f"Add your personal reasons for applying to {role} at {org}; no reason has been saved in your profile."
        elif "strength" in q_lower:
            suggested_answer = vault.get("strengths") or "Add your own strengths to the Reusable Application Vault to draft this answer."
            provenance = "Reusable Application Vault" if vault.get("strengths") else "User Input Required"
        elif "leadership" in q_lower:
            suggested_answer = vault.get("leadership_example") or "Add a real leadership example to the Reusable Application Vault to draft this answer."
            provenance = "Reusable Application Vault" if vault.get("leadership_example") else "User Input Required"
        else:
            summary = AIService.generate_professional_summary(profile)["summary"]
            suggested_answer = f"Use your own details to answer this question. Saved profile summary: {summary}"
            provenance = "Saved Profile Details; User Review Required"

        return {
            "question": question,
            "suggested_answer": suggested_answer,
            "provenance": provenance,
            "requires_user_review": True,
            "provider": AIService.get_provider_name()
        }
