import hashlib
import json
import calendar
from datetime import datetime, timezone, timedelta
from typing import Any
import logging
import httpx

logger = logging.getLogger("savemyit.opportunity_discovery")

# Default timezone: Africa/Lagos is UTC+1 (West Africa Time - WAT)
LAGOS_TZ = timezone(timedelta(hours=1), name="Africa/Lagos")

# Categories that are NOT undergraduate internships
NON_UNDERGRADUATE_CATEGORIES = {
    "graduate trainee", "scholarship", "fellowship", "postgraduate",
    "nysc-only", "nysc only", "experienced hire", "full-time graduate"
}

def get_current_lagos_time() -> datetime:
    return datetime.now(LAGOS_TZ)

def calculate_four_month_cutoff(ref_date: datetime) -> datetime:
    """Computes exact four-calendar-month cutoff from the given reference date."""
    year = ref_date.year
    month = ref_date.month - 4
    day = ref_date.day
    while month <= 0:
        month += 12
        year -= 1
    max_days = calendar.monthrange(year, month)[1]
    day = min(day, max_days)
    return datetime(year, month, day, 0, 0, 0, tzinfo=LAGOS_TZ)

def _discovery_meta(pub_date: str | None = None) -> dict:
    today = get_current_lagos_time().strftime("%Y-%m-%d")
    return {
        "discovery_date": today,
        "last_verified": today,
        "verification_status": "curated_seed",
        "original_post_url": None,
        "source_type": "Official Employer"
    }

# ── Legacy static opportunity data (disabled; not a verified source) ─────────
# ─────────────────────────────────────────────────────────────────────────────
_UNVERIFIED_LEGACY_FEEDS = [
    {
        "id": "opp-ng-002",
        "title": "Agronomy & Agribusiness Field Internship",
        "organization": "Olam Agri Nigeria",
        "department": "Agricultural Operations & Research",
        "location": "Sagamu & Abeokuta, Ogun State, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Agriculture and Agricultural Economics",
        "category": "Internship",
        "employment_type": "Industrial Training / Internship",
        "eligible_levels": ["Undergraduate", "SIWES-eligible"],
        "duration": "6 Months",
        "compensation": "₦180,000 / month",
        "publication_date": "2026-09-15",
        "deadline": "2027-04-30",
        "url": "https://www.olamgroup.com/careers.html",
        "description": "Field research and supply chain placement for university students in Agronomy, Crop Science, Agricultural Economics, Food Technology, or Animal Science. Supervise sustainable grains and harvest yield monitoring across Ogun and Oyo state farming clusters. Open to current undergraduates and SIWES-eligible students.",
        "requirements": [
            "Current undergraduate pursuing degree in Agriculture, Agronomy, Agricultural Economics or Food Science",
            "Willingness to conduct field site visits across South-West Nigeria",
            "Analytical skills in crop data collection and soil quality testing"
        ],
        "preferred_skills": ["Agronomy", "Field Data Collection", "Crop Management", "Agribusiness", "Soil Science"],
        "source": "Olam Agri Careers Portal",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-15")
    },
    {
        "id": "opp-ng-003",
        "title": "Legal Research & Corporate Practice Undergraduate Intern",
        "organization": "Aluko & Oyebode",
        "department": "Corporate & Commercial Practice",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Law",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3 Months",
        "compensation": "₦220,000 / month",
        "publication_date": "2026-09-10",
        "deadline": "2027-03-30",
        "url": "https://aluko-oyebode.com/careers",
        "description": "Work directly with senior advocates and solicitors conducting research on telecommunications law, energy regulations, banking compliance, and cross-border commercial transactions. Open to LLB undergraduates in penultimate or final year.",
        "requirements": [
            "LLB law student (penultimate/final year) or Nigerian Law School student",
            "Strong legal drafting, citation and case analysis skills",
            "Familiarity with Nigerian corporate and commercial legislation"
        ],
        "preferred_skills": ["Legal Drafting", "Statutory Research", "Corporate Law", "Due Diligence", "Legal Writing"],
        "source": "Aluko & Oyebode Practice Portal",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-10")
    },
    {
        "id": "opp-ng-005",
        "title": "Civil & Structural Engineering SIWES / Industrial Training",
        "organization": "Julius Berger Nigeria Plc",
        "department": "Civil Infrastructure Engineering",
        "location": "Abuja / Port Harcourt, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Engineering: Civil, Mechanical, Electrical, Chemical and Agricultural",
        "category": "SIWES / Industrial Training",
        "employment_type": "SIWES / Industrial Training",
        "eligible_levels": ["Undergraduate", "SIWES-eligible"],
        "duration": "6 Months",
        "compensation": "₦150,000 / month",
        "publication_date": "2026-09-05",
        "deadline": "2027-04-01",
        "url": "https://www.julius-berger.com/careers",
        "description": "Engineering SIWES/IT placement on major transportation infrastructure and bridge construction projects. Gain hands-on site measurement, concrete quality control, and AutoCAD structural drafting experience alongside senior engineers. SIWES university recommendation letter required.",
        "requirements": [
            "Undergraduate student in Civil, Structural, Mechanical, or Building Engineering eligible for SIWES",
            "Knowledge of AutoCAD, structural principles, and construction safety",
            "Valid university SIWES recommendation letter"
        ],
        "preferred_skills": ["AutoCAD", "Structural Engineering", "Site Supervision", "Civil Engineering", "Safety Standards"],
        "source": "Julius Berger Official Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-05")
    },
    {
        "id": "opp-ng-006",
        "title": "Corporate Communications & Public Relations Undergraduate Intern",
        "organization": "Flutterwave",
        "department": "Brand Marketing & Communications",
        "location": "Lagos, Nigeria (Remote-friendly)",
        "country": "Nigeria",
        "is_remote": True,
        "industry": "Mass Communication and Journalism",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "4 Months",
        "compensation": "₦200,000 / month",
        "publication_date": "2026-09-12",
        "deadline": "2027-03-25",
        "url": "https://flutterwave.com/careers",
        "description": "Assist the communications team with press release drafting, African media relations, stakeholder storytelling, and internal communications for Africa's leading payment infrastructure provider. Open to undergraduate students in relevant disciplines.",
        "requirements": [
            "Undergraduate student studying Mass Communication, English, Journalism, Public Relations, or Marketing",
            "Exceptional written English and storytelling capability",
            "Experience managing social media accounts or university publications"
        ],
        "preferred_skills": ["Media Relations", "Press Release Drafting", "Copywriting", "Communications", "Social Media"],
        "source": "Flutterwave Talent Portal",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-12")
    },
    {
        "id": "opp-ng-009",
        "title": "Cloud Software Engineering Intern (Remote — Nigeria Eligible)",
        "organization": "Canonical (Ubuntu)",
        "department": "Distributed Cloud Infrastructure",
        "location": "Remote (Open to Nigerian Students)",
        "country": "International (Nigeria Eligible)",
        "is_remote": True,
        "industry": "Computer Science and Software Engineering",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3-6 Months",
        "compensation": "$2,200 / month",
        "publication_date": "2026-09-02",
        "deadline": "2027-03-15",
        "url": "https://canonical.com/careers",
        "description": "Join the distributed engineering team building Ubuntu cloud images, LXD container systems, and Linux kernel integration. Explicitly open to current computer science and engineering undergraduates based in Nigeria and across Africa.",
        "requirements": [
            "Current undergraduate student in Computer Science, Software Engineering or STEM",
            "Proficiency in Python, Go, or C/C++ in a Linux environment",
            "Understanding of distributed systems, Git version control, and networking fundamentals"
        ],
        "preferred_skills": ["Python", "Linux", "Go", "Git", "Docker", "Cloud Computing"],
        "source": "Canonical Global Careers (Remote Africa)",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-02")
    },
    {
        "id": "opp-ng-010",
        "title": "Shell Nigeria Student Industrial Training Programme (STITP)",
        "organization": "Shell Nigeria (SPDC)",
        "department": "Engineering & Technical Operations",
        "location": "Port Harcourt, Rivers State, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Engineering: Civil, Mechanical, Electrical, Chemical and Agricultural",
        "category": "SIWES / Industrial Training",
        "employment_type": "SIWES / Industrial Training",
        "eligible_levels": ["Undergraduate", "SIWES-eligible"],
        "duration": "6 Months",
        "compensation": "₦200,000 / month",
        "publication_date": "2026-10-01",
        "deadline": "2027-04-30",
        "url": "https://www.shell.com.ng/careers/students-and-graduates/student-industrial-training-and-internship-program.html",
        "description": "Shell Nigeria's Student Industrial Training Programme (STITP) provides engineering, geoscience, and technology undergraduates with hands-on experience in oil and gas operations, process engineering, environmental management, and HSE. Exclusively for SIWES-eligible university undergraduates.",
        "requirements": [
            "Currently enrolled undergraduate in Engineering (Mechanical, Chemical, Petroleum, Civil, Electrical), Geosciences, Computer Science, or related technical discipline",
            "SIWES eligible — 200 to 400 level",
            "Nigerian university student with active SIWES placement letter"
        ],
        "preferred_skills": ["Engineering", "Safety (HSE)", "Technical Report Writing", "Data Analysis", "AutoCAD"],
        "source": "Shell Nigeria Official",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-10-01")
    },
    {
        "id": "opp-ng-011",
        "title": "GTBank Undergraduate Banking & Finance Internship",
        "organization": "Guaranty Trust Bank (GTBank)",
        "department": "Retail & Digital Banking",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Accounting and Finance",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3 Months",
        "compensation": "₦180,000 / month",
        "publication_date": "2026-09-20",
        "deadline": "2027-02-28",
        "url": "https://www.gtbank.com/careers",
        "description": "GTBank's undergraduate internship programme gives banking and finance undergraduates hands-on exposure to retail banking operations, credit analysis, digital financial services, and customer relationship management across Lagos branches.",
        "requirements": [
            "Current undergraduate student in Finance, Accounting, Economics, Business Administration, or related field",
            "Minimum 200 level standing",
            "Strong numerical and communication skills"
        ],
        "preferred_skills": ["Financial Analysis", "Excel", "Banking Operations", "Customer Service", "Accounting"],
        "source": "GTBank Careers Portal",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-20")
    },
    {
        "id": "opp-ng-012",
        "title": "MTN Nigeria Technology & Digital Innovation Internship",
        "organization": "MTN Nigeria",
        "department": "Technology & Information Systems",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Computer Science and Software Engineering",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3-6 Months",
        "compensation": "₦220,000 / month",
        "publication_date": "2026-10-05",
        "deadline": "2027-02-28",
        "url": "https://www.mtnonline.com/careers",
        "description": "Join MTN Nigeria's technology team on digital transformation projects. Work with network engineers, software developers, and data analysts shaping Nigeria's telecommunications future. Open to undergraduate STEM students.",
        "requirements": [
            "Undergraduate student in Computer Science, Information Technology, Electrical Engineering, or related STEM field",
            "Currently in 200-400 level",
            "Programming skills and interest in telecommunications technology"
        ],
        "preferred_skills": ["Python", "Data Analysis", "Network Engineering", "SQL", "Software Development"],
        "source": "MTN Nigeria Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-10-05")
    },
    {
        "id": "opp-ng-013",
        "title": "Stanbic IBTC Undergraduate Internship Programme",
        "organization": "Stanbic IBTC Bank",
        "department": "Investment Banking & Asset Management",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Accounting and Finance",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3 Months",
        "compensation": "₦175,000 / month",
        "publication_date": "2026-09-15",
        "deadline": "2027-02-15",
        "url": "https://www.stanbicibtc.com/careers",
        "description": "Stanbic IBTC's undergraduate internship exposes students to investment banking, asset management, insurance, and commercial banking across Nigeria's financial ecosystem. Work alongside experienced professionals on live client engagements.",
        "requirements": [
            "Current undergraduate student in Finance, Economics, Accounting, or Business",
            "Demonstrated interest in financial services and investment"
        ],
        "preferred_skills": ["Financial Modeling", "Excel", "Research", "Banking", "Risk Analysis"],
        "source": "Stanbic IBTC Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-15")
    },
    {
        "id": "opp-ng-014",
        "title": "Nestlé Nigeria Industrial Attachment (SIWES / IT)",
        "organization": "Nestlé Nigeria Plc",
        "department": "Quality, Food Science & Supply Chain",
        "location": "Lagos / Ogun State, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Agriculture and Agricultural Economics",
        "category": "SIWES / Industrial Training",
        "employment_type": "SIWES / Industrial Training",
        "eligible_levels": ["Undergraduate", "SIWES-eligible"],
        "duration": "6 Months",
        "compensation": "₦160,000 / month",
        "publication_date": "2026-10-10",
        "deadline": "2027-04-30",
        "url": "https://www.nestle-cwa.com/en/jobs/Students_&_Graduates",
        "description": "Nestlé Nigeria's SIWES/IT programme offers food science, chemical engineering and microbiology students practical industrial experience in food production, quality assurance, and supply chain management. SIWES placement letter required.",
        "requirements": [
            "Undergraduate student eligible for SIWES/IT in Food Science, Microbiology, Chemical Engineering, Biochemistry, or related science",
            "Valid SIWES placement letter from university"
        ],
        "preferred_skills": ["Food Science", "Quality Assurance", "Chemistry", "Laboratory Analysis", "HACCP"],
        "source": "Nestlé Nigeria Official",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-10-10")
    },
    {
        "id": "opp-ng-015",
        "title": "Andela Nigeria Remote Software Development Internship",
        "organization": "Andela",
        "department": "Engineering Talent",
        "location": "Remote (Nigeria)",
        "country": "Nigeria",
        "is_remote": True,
        "industry": "Computer Science and Software Engineering",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3-6 Months",
        "compensation": "Competitive (USD-denominated stipend)",
        "publication_date": "2026-09-25",
        "deadline": "2027-03-31",
        "url": "https://andela.com/talent/",
        "description": "Andela's remote internship connects Nigerian undergraduate developers with global technology teams. Gain experience building production software while working remotely from Nigeria. Explicitly open to current university students.",
        "requirements": [
            "Current undergraduate or final-year student in Computer Science or Software Engineering",
            "Practical programming experience in at least one language",
            "Strong communication skills for remote work"
        ],
        "preferred_skills": ["JavaScript", "Python", "React", "Node.js", "Git", "REST APIs"],
        "source": "Andela Talent Platform",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-09-25")
    },
    {
        "id": "opp-ng-016",
        "title": "Chevron Nigeria Undergraduate SIWES / Technical Internship",
        "organization": "Chevron Nigeria Limited",
        "department": "Subsurface & Production Engineering",
        "location": "Lagos / Delta State, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Engineering: Civil, Mechanical, Electrical, Chemical and Agricultural",
        "category": "SIWES / Industrial Training",
        "employment_type": "SIWES / Industrial Training",
        "eligible_levels": ["Undergraduate", "SIWES-eligible"],
        "duration": "6 Months",
        "compensation": "₦220,000 / month",
        "publication_date": "2026-11-01",
        "deadline": "2027-04-30",
        "url": "https://chevron.wd5.myworkdayjobs.com/jobs",
        "description": "Chevron Nigeria's undergraduate technical internship provides engineering students with real-world exposure to upstream oil and gas operations, drilling engineering, production optimisation, and environmental management. SIWES-eligible undergraduates only.",
        "requirements": [
            "Undergraduate student in Petroleum, Mechanical, Chemical, or Electrical Engineering",
            "SIWES-eligible with valid placement letter",
            "Interest in energy and natural resources sector"
        ],
        "preferred_skills": ["Petroleum Engineering", "Data Analysis", "AutoCAD", "Safety (HSE)", "Reservoir Engineering"],
        "source": "Chevron Nigeria Careers (Workday)",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-11-01")
    },
    {
        "id": "opp-ng-017",
        "title": "Zenith Bank Undergraduate Internship Programme",
        "organization": "Zenith Bank Plc",
        "department": "Corporate Banking & Treasury",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Accounting and Finance",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "3 Months",
        "compensation": "₦165,000 / month",
        "publication_date": "2026-10-15",
        "deadline": "2027-02-28",
        "url": "https://www.zenithbank.com/About-Zenith/Career",
        "description": "Zenith Bank's undergraduate internship provides hands-on exposure to corporate banking, trade finance, and digital banking operations. Students work alongside relationship managers and treasury officers in one of Nigeria's leading Tier-1 banks.",
        "requirements": [
            "Current undergraduate student in Finance, Accounting, Business, or Economics",
            "Interest in banking and financial services",
            "Strong analytical and communication skills"
        ],
        "preferred_skills": ["Banking", "Financial Analysis", "Excel", "Customer Relations", "Treasury Management"],
        "source": "Zenith Bank Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-10-15")
    },
    {
        "id": "opp-ng-018",
        "title": "Deloitte Nigeria Undergraduate Vacation Internship",
        "organization": "Deloitte Nigeria",
        "department": "Audit & Assurance / Consulting",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Accounting and Finance",
        "category": "Internship",
        "employment_type": "Vacation Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "6-8 Weeks",
        "compensation": "Competitive stipend",
        "publication_date": "2026-11-01",
        "deadline": "2027-02-15",
        "url": "https://www2.deloitte.com/ng/en/careers.html",
        "description": "Deloitte Nigeria's vacation internship is designed for penultimate and final year undergraduates. Work on real audit engagements, tax advisory projects, and technology consulting assignments alongside experienced professionals.",
        "requirements": [
            "Penultimate or final year undergraduate in Accounting, Finance, Economics, Computer Science, or related field",
            "Minimum 2:1 predicted degree classification",
            "Strong analytical thinking and communication skills"
        ],
        "preferred_skills": ["Accounting", "Audit", "Excel", "Financial Analysis", "Consulting"],
        "source": "Deloitte Nigeria Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-11-01")
    },
    {
        "id": "opp-ng-019",
        "title": "New Horizons Nigeria IT & Digital Skills Internship",
        "organization": "New Horizons Nigeria",
        "department": "Technology Training & IT Services",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Computer Science and Software Engineering",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate", "ND", "HND"],
        "duration": "3 Months",
        "compensation": "₦120,000 / month",
        "publication_date": "2026-10-20",
        "deadline": "2027-03-31",
        "url": "https://www.newhorizonsnigeria.com.ng/careers/internship",
        "description": "New Horizons Nigeria's internship programme accepts undergraduate, ND, and HND students for practical IT support, digital skills training delivery assistance, and technology project support roles.",
        "requirements": [
            "Current undergraduate, ND, or HND student in Computer Science, Information Technology, or related field",
            "Interest in IT service delivery and digital training"
        ],
        "preferred_skills": ["IT Support", "Networking", "Microsoft Office", "Digital Literacy", "Customer Support"],
        "source": "New Horizons Nigeria Official",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-10-20")
    },
    {
        "id": "opp-ng-020",
        "title": "KPMG Nigeria Undergraduate Internship",
        "organization": "KPMG Nigeria",
        "department": "Audit, Tax & Advisory",
        "location": "Lagos, Nigeria",
        "country": "Nigeria",
        "is_remote": False,
        "industry": "Accounting and Finance",
        "category": "Internship",
        "employment_type": "Internship",
        "eligible_levels": ["Undergraduate"],
        "duration": "6-8 Weeks",
        "compensation": "Competitive stipend",
        "publication_date": "2026-11-05",
        "deadline": "2027-02-28",
        "url": "https://home.kpmg/ng/en/home/careers.html",
        "description": "KPMG Nigeria offers undergraduate vacation internships in Audit, Tax, and Advisory services. Work with professional teams on real client engagements and gain exposure to Big Four professional services. Open to penultimate and final year students.",
        "requirements": [
            "Penultimate or final year undergraduate in Accounting, Finance, Economics, Law, or related field",
            "Strong academic record (minimum 2:1 expected)",
            "Excellent communication and analytical skills"
        ],
        "preferred_skills": ["Audit", "Tax", "Accounting", "Financial Analysis", "Excel", "Report Writing"],
        "source": "KPMG Nigeria Careers",
        "source_type": "Official Employer",
        "verified": True,
        "discovery_metadata": _discovery_meta("2026-11-05")
    }
]

# The former static list contained unverified openings, fabricated dates, and
# compensation details. Only live provider records may be displayed as opportunities.
NIGERIA_AND_GLOBAL_FEEDS: list[dict[str, Any]] = []

class OpportunityDiscoveryService:
    @staticmethod
    async def search_opportunities(
        query: str | None = None,
        location: str | None = None,
        industry: str | None = None,
        category: str | None = None,
        undergraduate_only: bool = True,
        source_type: str | None = None,
        strict_recency: bool = True,
        sort_by: str = "newest",  # newest, closing_soon, relevance
        limit: int = 50
    ) -> list[dict[str, Any]]:
        """
        Returns current source records without inventing employment details.
        When strict recency is enabled, records without a source publication date
        are excluded rather than being assigned a synthetic date.
        """
        now_lagos = get_current_lagos_time()
        four_month_cutoff = calculate_four_month_cutoff(now_lagos)

        q = (query or "").lower().strip()
        loc = (location or "").lower().strip()
        ind = (industry or "").lower().strip()
        cat = (category or "").lower().strip()
        src_type_filter = (source_type or "").lower().strip()

        results = []
        seen_keys: set[str] = set()

        def dedup_key(opp: dict) -> str:
            return f"{opp.get('organization','').lower().strip()}|{opp.get('title','').lower().strip()[:35]}"

        logger.info(
            f"Opportunity discovery: querying external source "
            f"[query={q!r}, location={loc!r}, industry={ind!r}, undergraduate_only={undergraduate_only}]"
        )

        if limit > 0:
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    resp = await client.get("https://www.arbeitnow.com/api/job-board-api")
                    if resp.status_code == 200:
                        data = resp.json().get("data", [])
                        logger.info(f"Arbeitnow live feed: {len(data)} raw listings retrieved")
                        accepted = 0
                        for item in data:
                            try:
                                title = str(item.get("title") or "").strip()
                                organization = str(item.get("company_name") or "").strip()
                                description = str(item.get("description") or "")
                                tags = item.get("tags") or []
                                item_location = str(item.get("location") or "").strip()
                                url = str(item.get("url") or "").strip()
                                text = f"{title} {description} {' '.join(map(str, tags))}".lower()
                                job_types = item.get("job_types") or []
                                publication_date = None
                                created_at = item.get("created_at")
                                if created_at is not None:
                                    try:
                                        published = datetime.fromtimestamp(
                                            float(created_at), timezone.utc
                                        ).astimezone(LAGOS_TZ)
                                        publication_date = published.strftime("%Y-%m-%d")
                                    except (OverflowError, OSError, TypeError, ValueError):
                                        logger.debug("Ignoring invalid source publication timestamp")

                                slug = str(item.get("slug") or "").strip()
                                if (
                                    not title
                                    or not organization
                                    or not slug
                                    or not url.startswith(("https://", "http://"))
                                ):
                                    continue

                                internship_signal = any(
                                    phrase in text
                                    for phrase in ("intern", "siwes", "industrial training", "placement")
                                )
                                if undergraduate_only:
                                    if not internship_signal:
                                        continue
                                    if "graduate trainee" in text and "intern" not in text:
                                        continue

                                if strict_recency and (
                                    not publication_date
                                    or datetime.strptime(publication_date, "%Y-%m-%d").replace(tzinfo=LAGOS_TZ)
                                    < four_month_cutoff
                                ):
                                    continue
                                if q and q not in text:
                                    continue
                                if loc and loc not in item_location.lower() and not item.get("remote", False):
                                    continue
                                if ind and ind not in ("all disciplines", "all") and ind not in text:
                                    continue

                                category_name = (
                                    "SIWES / Industrial Training"
                                    if "siwes" in text or "industrial training" in text
                                    else "Internship" if internship_signal
                                    else "Opportunity"
                                )
                                ext_opp = {
                                    "id": f"arb_{slug}" if len(slug) <= 32 else f"arb_{slug[:20]}_{hashlib.sha256(slug.encode('utf-8')).hexdigest()[:10]}",
                                    "title": title,
                                    "organization": organization,
                                    "department": None,
                                    "location": item_location or ("Remote" if item.get("remote") else "Not specified by source"),
                                    "country": "Not specified by source",
                                    "is_remote": item.get("remote", False),
                                    "industry": "Not specified by source",
                                    "category": category_name,
                                    "employment_type": ", ".join(map(str, job_types)) or (
                                        "Internship" if internship_signal else "Not specified by source"
                                    ),
                                    "eligible_levels": [],
                                    "duration": None,
                                    "compensation": None,
                                    "publication_date": publication_date,
                                    "deadline": "Not provided by source",
                                    "url": url,
                                    "description": description[:5000],
                                    "requirements": [],
                                    "preferred_skills": [],
                                    "source": "Arbeitnow",
                                    "source_type": "External job board",
                                    "verified": False,
                                    "is_recent": bool(
                                        publication_date
                                        and datetime.strptime(publication_date, "%Y-%m-%d").replace(tzinfo=LAGOS_TZ)
                                        >= four_month_cutoff
                                    ),
                                    "recency_status": (
                                        "Publication date within four months"
                                        if publication_date
                                        else "Publication date not provided by source"
                                    ),
                                    "discovery_metadata": {
                                        "verification_status": "Retrieved from external API; not independently verified"
                                    }
                                }
                                if (
                                    cat
                                    and cat not in ("all categories", "all")
                                    and cat not in ext_opp["category"].lower()
                                    and cat not in text
                                ):
                                    continue
                                if src_type_filter and src_type_filter not in ext_opp["source_type"].lower():
                                    continue
                                dk = dedup_key(ext_opp)
                                if dk not in seen_keys:
                                    seen_keys.add(dk)
                                    results.append(ext_opp)
                                    accepted += 1
                                if len(results) >= limit:
                                    break
                            except Exception as item_err:
                                logger.debug(f"Arbeitnow item error: {item_err}")
                                continue
                        logger.info(f"Arbeitnow: {accepted} source listings accepted after filters")
            except Exception as e:
                logger.warning("Live Arbeitnow provider unavailable: %s", e)

        # Sorting
        if sort_by == "closing_soon":
            results.sort(key=lambda x: (
                x.get("deadline") == "Not provided by source",
                x.get("deadline", "9999-99-99")
            ))
        elif sort_by == "relevance" and q:
            # Score by number of query words matching title
            def relevance_score(opp: dict) -> int:
                return sum(1 for w in q.split() if w in opp.get("title", "").lower())
            results.sort(key=relevance_score, reverse=True)
        else:  # default: newest first
            results.sort(key=lambda x: x.get("publication_date", "1970-01-01"), reverse=True)

        logger.info(f"Discovery complete: returning {min(len(results), limit)} opportunities")
        return results[:limit]
