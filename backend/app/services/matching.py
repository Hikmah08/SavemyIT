from typing import Any
from app.models.schemas import FullProfile, Opportunity, MatchResult

class MatchingEngine:
    @staticmethod
    def calculate_match(profile: FullProfile, opportunity: Opportunity) -> MatchResult:
        """
        Multi-factor match engine:
        1. Skills alignment (40%)
        2. Educational degree fit (20%)
        3. Location & Relocation preferences (20%)
        4. Industry preferences (20%)
        """
        # Gather skills from both legacy string list and structured skill records
        all_skills = profile.get_skill_names()
        profile_skills_lower = {s.lower().strip() for s in all_skills}
        req_skills_lower = {s.lower().strip() for s in opportunity.preferred_skills}
        
        # Track proficiency bonuses for advanced/expert/core skills
        skill_records_map = {sr.name.lower().strip(): sr for sr in profile.skill_records}
        
        matching_skills = [
            s for s in opportunity.preferred_skills 
            if s.lower().strip() in profile_skills_lower
        ]
        missing_skills = [
            s for s in opportunity.preferred_skills 
            if s.lower().strip() not in profile_skills_lower
        ]
        
        # Base skill score: 40%
        base_skill_ratio = (len(matching_skills) / len(req_skills_lower)) if req_skills_lower else 0.875
        skills_score = base_skill_ratio * 40.0
        
        if opportunity.eligible_levels and profile.education:
            edu_score = 20.0
            education_fit = "Profile education is listed; confirm the source eligibility criteria."
        elif not opportunity.eligible_levels:
            edu_score = 10.0
            education_fit = "Eligibility information was not provided by the source."
        else:
            edu_score = 5.0
            education_fit = "Required education details are missing from the profile."
            
        # Location preferences check
        prefs = profile.preferences
        loc_score = 0.0
        warnings = []
        is_remote_friendly = opportunity.is_remote and prefs.allow_remote
        
        matches_preferred_city = any(
            city.lower() in opportunity.location.lower() or opportunity.location.lower() in city.lower()
            for city in prefs.preferred_cities
        )
        
        if is_remote_friendly:
            loc_score = 20.0
            location_fit = f"Remote-friendly opportunity matching remote preference ({opportunity.location})"
        elif matches_preferred_city:
            loc_score = 20.0
            location_fit = f"Direct match with target internship city ({opportunity.location})"
        elif prefs.willing_to_relocate:
            loc_score = 15.0
            location_fit = f"Opportunity in {opportunity.location} aligns with willingness to relocate"
        else:
            loc_score = 5.0
            location_fit = f"Opportunity in {opportunity.location} differs from your target cities"
            warnings.append(f"Location consideration: Opportunity is in {opportunity.location}. Relocation or commute required.")
            
        # Industry preferences
        ind_score = 10.0
        matches_industry = any(
            ind.lower() in opportunity.industry.lower()
            for ind in prefs.preferred_industries
        )
        if matches_industry:
            ind_score = 20.0
            industry_fit = f"Matches preferred industry ({opportunity.industry})"
        else:
            industry_fit = f"Opportunity in {opportunity.industry} is outside listed top industries"
            
        total_percentage = int(min(100, round(skills_score + edu_score + loc_score + ind_score)))
        
        explanation = (
            f"Evaluated match at {total_percentage}% based on skills alignment ({len(matching_skills)}/{len(opportunity.preferred_skills)} matched), "
            f"education status, and multi-location preferences. This evaluation is an algorithmic estimate and does not guarantee employer eligibility."
        )
        
        recommended_actions = []
        if missing_skills:
            recommended_actions.append(f"Consider referencing relevant academic projects or transferable experience with: {', '.join(missing_skills)}.")
        recommended_actions.append("Review company requirements and tailor cover letter to their technical challenges.")
        
        return MatchResult(
            opportunity_id=opportunity.id,
            overall_match_percentage=total_percentage,
            skills_match=matching_skills,
            missing_skills=missing_skills,
            education_fit=education_fit,
            location_fit=location_fit,
            industry_fit=industry_fit,
            warnings=warnings,
            explanation=explanation,
            recommended_actions=recommended_actions
        )
