"""Explainable profile-to-listing fit estimate.

Scoring model (weights sum to 100):
  skills 40, education 20, location 20, industry 20.

Each factor yields a score in [0, 1]. When a factor cannot be assessed because
the listing or the profile lacks the data, it is scored at the neutral 0.5 —
neither evidence of fit nor of misfit — and reported as unassessed. The overall
percentage is ``sum(weight * score)``, so the per-factor ``points`` always add
up to the headline number, and ``data_coverage_percentage`` states how much of
the weight was backed by actual data. Missing data therefore can never produce
a strong match on its own.

This is a comparison of saved profile facts with listing text. It is not an
eligibility decision; only the employer can determine eligibility.
"""
from __future__ import annotations

import re

from app.models.schemas import FullProfile, MatchFactor, MatchResult, Opportunity

WEIGHTS = {"skills": 40, "education": 20, "location": 20, "industry": 20}
NEUTRAL = 0.5
NOT_SPECIFIED = {"", "not specified by source", "not provided by source", "n/a"}

_LEVEL_KEYWORDS = {
    "undergraduate": ("undergraduate", "bachelor", "b.sc", "bsc", "b.eng", "beng", "b.a", "b.tech",
                      "llb", "mbbs", "100 level", "200 level", "300 level", "400 level", "500 level"),
    "national diploma": ("national diploma", "ond", " nd"),
    "higher national diploma": ("higher national diploma", "hnd"),
    "postgraduate": ("master", "msc", "m.sc", "mba", "phd", "postgraduate"),
}


def _norm(value: str | None) -> str:
    return " ".join(str(value or "").lower().split())


def _specified(value: str | None) -> bool:
    return _norm(value) not in NOT_SPECIFIED


def _level_tags(text: str) -> set[str]:
    padded = f" {_norm(text)} "
    tags = {tag for tag, words in _LEVEL_KEYWORDS.items() if any(word in padded for word in words)}
    if "higher national diploma" in tags:
        tags.discard("national diploma")  # "HND" text also contains "national diploma"
    return tags


def _contains_phrase(haystack: str, needle: str) -> bool:
    needle = _norm(needle)
    return bool(needle) and re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", _norm(haystack)) is not None


class MatchingEngine:
    @staticmethod
    def calculate_match(profile: FullProfile, opportunity: Opportunity) -> MatchResult:
        factors: list[MatchFactor] = []
        warnings: list[str] = []

        def add(name: str, assessed: bool, score: float, detail: str) -> None:
            score = max(0.0, min(1.0, score if assessed else NEUTRAL))
            factors.append(MatchFactor(
                factor=name, weight=WEIGHTS[name], assessed=assessed, score=round(score, 3),
                points=round(WEIGHTS[name] * score, 1), detail=detail,
            ))

        # 1. Skills — only listing-provided skill tags are compared, by exact normalised name.
        profile_skills = {_norm(s) for s in profile.get_skill_names() if _norm(s)}
        listing_skills = list(dict.fromkeys(s for s in opportunity.preferred_skills if _norm(s)))
        matching_skills = [s for s in listing_skills if _norm(s) in profile_skills]
        missing_skills = [s for s in listing_skills if _norm(s) not in profile_skills]
        if listing_skills:
            ratio = len(matching_skills) / len(listing_skills)
            add("skills", True, ratio,
                f"{len(matching_skills)} of {len(listing_skills)} listing skill tags appear in your profile.")
        else:
            add("skills", False, NEUTRAL, "The source lists no skill tags, so skills could not be compared.")

        # 2. Education — compare stated eligible levels with the levels in the profile.
        if not opportunity.eligible_levels:
            education_fit = "Eligibility information was not provided by the source."
            add("education", False, NEUTRAL, education_fit)
        elif not profile.education:
            education_fit = "Required education details are missing from the profile."
            add("education", True, 0.0, education_fit)
            warnings.append("Add your education so it can be compared with the listing's stated eligibility.")
        else:
            wanted = set().union(*(_level_tags(level) for level in opportunity.eligible_levels))
            have = set().union(*(
                _level_tags(" ".join(filter(None, (e.level, e.degree_type, e.course))))
                for e in profile.education
            ))
            if wanted and have and wanted & have:
                education_fit = "Profile education level matches a level named by the source; confirm the full criteria at the source."
                add("education", True, 1.0, education_fit)
            elif wanted and have:
                education_fit = "Profile education level differs from the levels named by the source."
                add("education", True, 0.2, education_fit)
                warnings.append("The listing names different eligible education levels: " + ", ".join(opportunity.eligible_levels))
            else:
                education_fit = "Profile education is listed but its level could not be compared; add your level or degree type."
                add("education", True, NEUTRAL, education_fit)

        # 3. Location
        prefs = profile.preferences
        listing_location = opportunity.location if _specified(opportunity.location) else ""
        preferred_places = [
            place for place in [
                *prefs.preferred_cities,
                *(loc.city for loc in prefs.locations if loc.city),
                *(loc.region for loc in prefs.locations if loc.region),
            ] if _norm(place)
        ]
        preferred_countries = [
            c for c in [*prefs.preferred_countries, *(loc.country for loc in prefs.locations)] if _norm(c)
        ]
        if opportunity.is_remote and prefs.allow_remote:
            location_fit = "Remote listing and your preferences allow remote work."
            add("location", True, 1.0, location_fit)
        elif not listing_location:
            location_fit = "The source does not state a location."
            add("location", False, NEUTRAL, location_fit)
        elif not preferred_places and not preferred_countries:
            location_fit = f"Listing is in {listing_location}; add preferred locations to compare."
            add("location", False, NEUTRAL, location_fit)
        elif any(_contains_phrase(listing_location, place) for place in preferred_places):
            location_fit = f"Listing location ({listing_location}) matches a preferred location."
            add("location", True, 1.0, location_fit)
        elif any(_contains_phrase(listing_location, country) for country in preferred_countries):
            location_fit = f"Listing is in a preferred country ({listing_location}) but not a preferred city."
            add("location", True, 0.75 if prefs.willing_to_relocate else 0.6, location_fit)
        elif prefs.willing_to_relocate:
            location_fit = f"Listing in {listing_location} is outside your preferred locations; you indicated willingness to relocate."
            add("location", True, 0.5, location_fit)
        else:
            location_fit = f"Listing in {listing_location} is outside your preferred locations."
            add("location", True, 0.1, location_fit)
            warnings.append(f"Location consideration: Opportunity is in {listing_location}. Relocation or commute required.")

        # 4. Industry
        listing_industry = opportunity.industry if _specified(opportunity.industry) else ""
        preferred_industries = [i for i in prefs.preferred_industries if _norm(i)]
        if not listing_industry:
            industry_fit = "The source does not state an industry."
            add("industry", False, NEUTRAL, industry_fit)
        elif not preferred_industries:
            industry_fit = f"Listing industry is {listing_industry}; add preferred industries to compare."
            add("industry", False, NEUTRAL, industry_fit)
        elif any(
            _contains_phrase(listing_industry, ind) or _contains_phrase(ind, listing_industry)
            for ind in preferred_industries
        ):
            industry_fit = f"Matches preferred industry ({listing_industry})."
            add("industry", True, 1.0, industry_fit)
        else:
            industry_fit = f"Listing industry ({listing_industry}) is outside your preferred industries."
            add("industry", True, 0.2, industry_fit)

        total_points = sum(f.points for f in factors)
        total_percentage = int(round(max(0.0, min(100.0, total_points))))
        coverage = int(round(sum(f.weight for f in factors if f.assessed)))
        unassessed = [f.factor for f in factors if not f.assessed]

        explanation = (
            f"Estimated fit {total_percentage}%: skills {len(matching_skills)}/{len(listing_skills)} matched. "
            f"{coverage}% of the score is based on data present in both your profile and the listing"
            + (f"; {', '.join(unassessed)} could not be assessed and were scored neutral (50%)." if unassessed else ".")
            + " This is an algorithmic estimate and does not guarantee employer eligibility."
        )

        recommended_actions = []
        if missing_skills:
            recommended_actions.append(
                "Only add these skills if you genuinely have them; otherwise reference related coursework or "
                f"transferable experience: {', '.join(missing_skills)}."
            )
        if opportunity.requirements:
            recommended_actions.append("Check each employer requirement on the original listing before applying.")
        recommended_actions.append("Review the original listing and tailor your cover letter to what it asks for.")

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
            recommended_actions=recommended_actions,
            factors=factors,
            data_coverage_percentage=coverage,
        )
