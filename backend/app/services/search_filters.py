"""Location and discipline matching for the Opportunity Finder filters.

The finder sends the most specific place the user picked (a city, a state/region or a
country) and a discipline label such as "Computer Science and Software Engineering".
Neither appears verbatim in source listings, so both are matched on their meaningful
parts instead of as whole phrases.
"""
from __future__ import annotations

import re

from app.api.v1.locations import LOCATION_DATA

_REGION_ALIASES = {"federal capital territory": ("abuja", "fct")}
_STOPWORDS = {"and", "of", "the", "public", "science", "studies", "mass", "urban"}
ANY_DISCIPLINE = {"", "all", "all disciplines"}
ANY_LOCATION = {"", "any", "all", "all countries"}
REMOTE_TERMS = {"remote", "online", "any"}


def _norm(value: object) -> str:
    return " ".join(str(value or "").lower().split())


def _has_word(text: str, word: str) -> bool:
    return bool(word) and re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", text) is not None


def _country_of(place: str) -> str | None:
    for country, regions in LOCATION_DATA.items():
        if _norm(country) == place:
            return _norm(country)
        for region, cities in regions.items():
            if _norm(region) == place or place in {_norm(c) for c in cities}:
                return _norm(country)
    return None


def _place_terms(place: str) -> set[str]:
    terms = {place}
    if place.endswith(" state"):
        terms.add(place[: -len(" state")])  # "Lagos State" -> "lagos"
    terms.update(_REGION_ALIASES.get(place, ()))
    return {t for t in terms if t}


def location_matches(record_location: object, is_remote: bool, requested: str | None) -> bool:
    """True when a listing is in, or open to, the place the user selected.

    Nationwide listings (location exactly the country, e.g. "Nigeria") match any
    state or city in that country, because the source does not restrict placement.
    """
    place = _norm(requested)
    if place in ANY_LOCATION:
        return True
    location = _norm(record_location)
    if place in REMOTE_TERMS:
        return bool(is_remote) or "remote" in location
    if any(_has_word(location, term) for term in _place_terms(place)):
        return True
    country = _country_of(place)
    if not country:
        return False
    if location == country:
        return True
    # Remote roles that state eligibility for this country, e.g. "Remote (Nigeria eligibility stated)".
    return "remote" in location and _has_word(location, country)


def discipline_keywords(discipline: str) -> list[str]:
    words = re.findall(r"[a-z]+", _norm(discipline))
    return [w for w in words if w not in _STOPWORDS and len(w) > 2]


def discipline_matches(searchable_text: object, discipline: str | None, *, discipline_neutral: bool) -> bool:
    """True when the listing text mentions any keyword of the selected discipline.

    Programme/portal records (``discipline_neutral``) such as SIWES schemes are open
    across disciplines, so a discipline filter does not exclude them.
    """
    if _norm(discipline) in ANY_DISCIPLINE:
        return True
    if discipline_neutral:
        return True
    text = _norm(searchable_text)
    return any(_has_word(text, keyword) for keyword in discipline_keywords(discipline or ""))


STUDENT_CATEGORIES = {"internship", "siwes / industrial training"}


def query_matches(searchable_text: object, query: str | None) -> bool:
    """Every word of the query must appear somewhere in the listing (any order).

    "software intern" matches a listing mentioning "Software" and "Internship"; the
    old behaviour required the whole phrase verbatim and found nothing.
    """
    words = re.findall(r"[a-z0-9+#.]+", _norm(query))
    if not words:
        return True
    text = _norm(searchable_text)
    return all(word in text for word in words)


def is_student_listing(category: object) -> bool:
    return _norm(category) in STUDENT_CATEGORIES
