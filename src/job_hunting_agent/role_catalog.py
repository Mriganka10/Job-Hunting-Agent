"""Job titles offered as Target role suggestions on the dashboard.

The browser downloads this list once (``GET /api/roles``) and filters it while
the user types, so suggestions appear instantly. Users can still type any role
that is not in the list.

Titles use the wording Indian job boards (Naukri, LinkedIn India, Foundit) use
most, so a chosen role also works well as a search query.
"""

from __future__ import annotations

import re

from .resume import Resume

# Grouped by job family. The order inside a group is roughly by demand.
ROLE_GROUPS: dict[str, tuple[str, ...]] = {
    "Software": (
        "Software Engineer", "Software Developer", "Python Developer", "Java Developer",
        "Full Stack Developer", "Backend Developer", "Frontend Developer", "React Developer",
        "Node.js Developer", "Angular Developer", ".NET Developer", "PHP Developer",
        "Golang Developer", "Android Developer", "iOS Developer", "Flutter Developer",
        "Mobile App Developer", "Web Developer", "Software Development Engineer (SDE)",
        "Associate Software Engineer", "Senior Software Engineer", "Technical Lead",
        "Software Architect", "Embedded Software Engineer", "Firmware Engineer",
        "Game Developer", "Salesforce Developer", "SAP ABAP Developer",
        "QA Engineer", "Test Engineer", "Automation Test Engineer", "SDET",
        "Manual Tester", "Performance Test Engineer",
    ),
    "AI and data": (
        "AI Engineer", "AI Developer", "Machine Learning Engineer", "Data Scientist",
        "Generative AI Engineer", "LLM Engineer", "NLP Engineer", "Computer Vision Engineer",
        "Deep Learning Engineer", "MLOps Engineer", "AI Research Engineer", "Research Scientist",
        "Prompt Engineer", "Data Analyst", "Business Analyst", "Data Engineer",
        "Big Data Engineer", "Analytics Engineer", "ETL Developer", "BI Developer",
        "Power BI Developer", "Tableau Developer", "Business Intelligence Analyst",
        "SQL Developer", "Database Administrator", "Data Architect", "Statistician",
        "Quantitative Analyst", "Product Analyst", "Reporting Analyst", "MIS Executive",
    ),
    "Cloud, DevOps and security": (
        "DevOps Engineer", "Cloud Engineer", "AWS Cloud Engineer", "Azure Cloud Engineer",
        "Site Reliability Engineer", "Platform Engineer", "Kubernetes Engineer",
        "System Administrator", "Linux Administrator", "Network Engineer",
        "Cyber Security Analyst", "Security Engineer", "SOC Analyst", "Penetration Tester",
        "IT Support Engineer", "Technical Support Engineer", "Desktop Support Engineer",
        "Cloud Architect", "Solutions Architect",
    ),
    "Product, project and design": (
        "Product Manager", "Associate Product Manager", "Product Owner", "Project Manager",
        "Program Manager", "Scrum Master", "Delivery Manager", "Business Analyst (IT)",
        "UI/UX Designer", "UX Designer", "UI Designer", "Product Designer", "Graphic Designer",
        "Visual Designer", "Motion Graphics Designer", "Video Editor", "Content Writer",
        "Technical Writer", "Copywriter", "Content Strategist",
    ),
    "Business, sales and marketing": (
        "Sales Executive", "Business Development Executive", "Business Development Manager",
        "Inside Sales Representative", "Sales Manager", "Account Manager", "Key Account Manager",
        "Pre-Sales Consultant", "Digital Marketing Executive", "Digital Marketing Manager",
        "SEO Specialist", "Social Media Manager", "Performance Marketing Manager",
        "Marketing Manager", "Brand Manager", "Growth Manager", "Customer Success Manager",
        "Customer Support Executive", "Relationship Manager", "Management Trainee",
        "Operations Executive", "Operations Manager", "Management Consultant",
        "Strategy Analyst", "E-commerce Executive",
    ),
    "Finance, accounting and legal": (
        "Financial Analyst", "Accountant", "Chartered Accountant", "Accounts Executive",
        "Audit Associate", "Internal Auditor", "Tax Consultant", "GST Consultant",
        "Investment Banking Analyst", "Equity Research Analyst", "Credit Analyst",
        "Risk Analyst", "Compliance Officer", "Company Secretary", "Legal Associate",
        "Corporate Lawyer", "Paralegal", "Payroll Executive", "Finance Manager",
    ),
    "HR and administration": (
        "HR Executive", "HR Generalist", "HR Business Partner", "HR Manager", "Recruiter",
        "Technical Recruiter", "Talent Acquisition Specialist", "Admin Executive",
        "Office Administrator", "Executive Assistant", "Back Office Executive",
        "Data Entry Operator",
    ),
    "Engineering and manufacturing": (
        "Mechanical Engineer", "Civil Engineer", "Electrical Engineer", "Electronics Engineer",
        "Production Engineer", "Quality Engineer", "Maintenance Engineer", "Design Engineer",
        "Site Engineer", "Project Engineer", "Instrumentation Engineer", "Process Engineer",
        "Automobile Engineer", "Chemical Engineer", "Structural Engineer", "HVAC Engineer",
        "Supply Chain Analyst", "Procurement Executive", "Logistics Executive",
        "Warehouse Manager", "Purchase Executive",
    ),
    "Healthcare, education and other": (
        "Staff Nurse", "Pharmacist", "Medical Representative", "Medical Coder",
        "Clinical Research Associate", "Lab Technician", "Physiotherapist",
        "Teacher", "Lecturer", "Assistant Professor", "Academic Counsellor", "Trainer",
        "Hotel Management Trainee", "Customer Service Associate", "Bank PO",
        "Graduate Engineer Trainee", "Intern",
    ),
}

# The full worldwide list (role_titles.py), plus the Indian-market titles above.
from .role_titles import TITLE_GROUPS  # noqa: E402

_LEGACY_GROUPS = ROLE_GROUPS
ROLE_GROUPS = {group: tuple(titles) for group, titles in TITLE_GROUPS.items()}
_known = {title.casefold() for titles in ROLE_GROUPS.values() for title in titles}
_extra = tuple(dict.fromkeys(
    title for titles in _LEGACY_GROUPS.values() for title in titles if title.casefold() not in _known
))
if _extra:
    ROLE_GROUPS["Other roles"] = _extra

# MBA and campus roles from the job areas that the lists above do not name yet.
from .job_areas import JOB_AREAS  # noqa: E402

_known = {title.casefold() for titles in ROLE_GROUPS.values() for title in titles}
_mba = tuple(dict.fromkeys(title for titles in JOB_AREAS.values() for title in titles if title.casefold() not in _known))
if _mba:
    ROLE_GROUPS["MBA and management roles"] = _mba


def _dedupe(titles):
    seen: set[str] = set()
    for title in titles:
        if title.casefold() not in seen:
            seen.add(title.casefold())
            yield title


ROLE_CATALOG: tuple[str, ...] = tuple(_dedupe(role for roles in ROLE_GROUPS.values() for role in roles))

# Seniority and level words the picker can put in front of any title.
TITLE_PREFIXES: tuple[str, ...] = (
    "Senior", "Junior", "Lead", "Principal", "Staff", "Associate", "Assistant", "Trainee", "Head of", "Chief",
    "Deputy", "Graduate", "Entry Level", "Intern",
)

# Shown when the field is focused and empty: in-demand roles across families.
DEFAULT_ROLES: tuple[str, ...] = (
    "Software Engineer", "Data Analyst", "Data Scientist", "Machine Learning Engineer",
    "AI Engineer", "Full Stack Developer", "Python Developer", "Java Developer",
    "Data Engineer", "DevOps Engineer", "Business Analyst", "Product Manager",
    "UI/UX Designer", "Digital Marketing Executive", "Sales Executive", "HR Executive",
    "Financial Analyst", "Accountant", "Mechanical Engineer", "Graduate Engineer Trainee",
)

_GROUP_OF: dict[str, str] = {}
for _group_name, _roles in ROLE_GROUPS.items():
    for _role in _roles:
        _GROUP_OF.setdefault(_role, _group_name)


def catalog_payload(resume_roles: tuple[str, ...] | list[str] = ()) -> dict:
    """The full list for the browser, with resume-based roles first in the defaults."""
    from_resume = [role for role in dict.fromkeys(_tidy(item) for item in resume_roles) if role]
    defaults = list(dict.fromkeys([*from_resume, *DEFAULT_ROLES]))[:20]
    return {
        "roles": [{"title": role, "group": _GROUP_OF.get(role, "")} for role in ROLE_CATALOG],
        "defaults": defaults,
        "from_resume": from_resume,
        "prefixes": list(TITLE_PREFIXES),
        "areas": {area: list(roles) for area, roles in JOB_AREAS.items()},
    }


_ROLE_NOUN_RE = re.compile(
    r"\b(?:engineer|developer|analyst|scientist|manager|designer|architect|administrator|accountant|"
    r"consultant|executive|specialist|recruiter|writer|teacher|lecturer|professor|nurse|pharmacist|"
    r"auditor|officer|associate|lead|tester|programmer|owner|master|counsel|lawyer)\b",
    re.I,
)


def roles_from_resume(resume: Resume, limit: int = 6) -> list[str]:
    """Job titles the resume itself names ("Data Analyst"), as catalog titles.

    Single words the parser also tracks ("sales", "marketing", "machine
    learning") describe work or skills, not the candidate's job title, so
    they are not suggested.
    """
    lookup = {role.casefold(): role for role in ROLE_CATALOG}
    matches: list[str] = []
    for raw in resume.inferred_roles:
        key = " ".join(str(raw).casefold().split())
        if not _ROLE_NOUN_RE.search(key) and key not in {"sre"}:
            continue
        if key in lookup:
            matches.append(lookup[key])
        elif key in _ALIASES:
            matches.append(_ALIASES[key])
    return list(dict.fromkeys(matches))[:limit]


_ALIASES = {
    "ml engineer": "Machine Learning Engineer",
    "machine learning": "Machine Learning Engineer",
    "ai developer": "AI Developer",
    "nlp engineer": "NLP Engineer",
    "sre": "Site Reliability Engineer",
    "site reliability": "Site Reliability Engineer",
    "devops": "DevOps Engineer",
    "backend": "Backend Developer",
    "frontend": "Frontend Developer",
    "full stack": "Full Stack Developer",
    "bi analyst": "Business Intelligence Analyst",
    "ux designer": "UX Designer",
    "ui designer": "UI Designer",
    "hr manager": "HR Manager",
    "recruiter": "Recruiter",
    "talent acquisition": "Talent Acquisition Specialist",
    "registered nurse": "Staff Nurse",
    "nurse": "Staff Nurse",
    "chartered accountant": "Chartered Accountant",
    "digital marketing": "Digital Marketing Executive",
    "business development": "Business Development Executive",
}


def _tidy(value: str) -> str:
    text = " ".join(str(value or "").split()).strip(" ,;|")
    if not text:
        return ""
    lookup = {role.casefold(): role for role in ROLE_CATALOG}
    if text.casefold() in lookup:
        return lookup[text.casefold()]
    expanded = _ALIASES.get(text.casefold())
    if expanded:
        return expanded
    # Keep acronyms such as AI, ML, UI, UX, QA, SDE upper case.
    return " ".join(word.upper() if word.upper() in _ACRONYMS else word[:1].upper() + word[1:] for word in text.split())


_ACRONYMS = {"AI", "ML", "UI", "UX", "QA", "SDE", "SDET", "BI", "HR", "IT", "SEO", "NLP", "LLM", "SRE", "SAP", "MIS", "GST", "PO", "AWS", "ETL"}


# Other titles employers use for the same job. Kept to the same work, not
# neighbouring careers: "Data Analyst" includes "MIS Analyst" but not
# "Product Analyst" or "Data Scientist", which hire for different skills.
SAME_ROLE_TITLES: dict[str, tuple[str, ...]] = {
    "data analyst": ("Business Data Analyst", "MIS Analyst", "Reporting Analyst", "Business Intelligence Analyst", "Power BI Developer", "Data Analytics Associate"),
    "business analyst": ("Business Systems Analyst", "IT Business Analyst", "Functional Analyst"),
    "data scientist": ("Applied Scientist", "Data Science Engineer", "Decision Scientist"),
    "machine learning engineer": ("ML Engineer", "AI/ML Engineer", "Deep Learning Engineer", "Applied ML Engineer"),
    "ai engineer": ("AI/ML Engineer", "Generative AI Engineer", "LLM Engineer", "AI Developer"),
    "ai developer": ("AI Engineer", "AI/ML Developer", "Generative AI Developer"),
    "nlp engineer": ("NLP Developer", "Natural Language Processing Engineer"),
    "computer vision engineer": ("Vision Engineer", "Image Processing Engineer"),
    "data engineer": ("Big Data Engineer", "ETL Developer", "Data Pipeline Engineer", "Analytics Engineer"),
    "software engineer": ("Software Developer", "SDE", "Application Developer", "Programmer"),
    "software developer": ("Software Engineer", "Application Developer", "Programmer"),
    "python developer": ("Python Engineer", "Django Developer", "Backend Developer (Python)"),
    "java developer": ("Java Engineer", "Java Backend Developer", "Spring Boot Developer"),
    "backend developer": ("Backend Engineer", "Server-side Developer", "API Developer"),
    "backend engineer": ("Backend Developer", "Server-side Engineer", "API Developer"),
    "frontend developer": ("Front-End Engineer", "UI Developer", "React Developer", "Web Developer"),
    "full stack developer": ("Full Stack Engineer", "MERN Stack Developer", "Web Developer"),
    "web developer": ("Website Developer", "Frontend Developer", "Full Stack Developer"),
    "react developer": ("React JS Developer", "Frontend Developer", "UI Developer"),
    "android developer": ("Android Engineer", "Mobile App Developer (Android)"),
    "devops engineer": ("Site Reliability Engineer", "Platform Engineer", "Cloud DevOps Engineer", "Build and Release Engineer"),
    "cloud engineer": ("Cloud Support Engineer", "AWS Engineer", "Cloud Infrastructure Engineer"),
    "qa engineer": ("Test Engineer", "Software Tester", "Quality Analyst", "QA Analyst"),
    "test engineer": ("QA Engineer", "Software Tester", "Quality Analyst"),
    "ui/ux designer": ("UX Designer", "UI Designer", "Product Designer"),
    "graphic designer": ("Visual Designer", "Creative Designer"),
    "digital marketing executive": ("Digital Marketing Specialist", "Performance Marketing Executive", "SEO Executive"),
    "sales executive": ("Sales Associate", "Business Development Executive", "Inside Sales Executive"),
    "hr executive": ("HR Associate", "HR Generalist", "Talent Acquisition Executive"),
    "recruiter": ("Talent Acquisition Specialist", "HR Recruiter", "Technical Recruiter"),
    "financial analyst": ("Finance Analyst", "FP&A Analyst"),
    "accountant": ("Accounts Executive", "Accounts Associate", "Junior Accountant"),
    "mechanical engineer": ("Design Engineer (Mechanical)", "Production Engineer", "Maintenance Engineer"),
    "civil engineer": ("Site Engineer", "Structural Engineer", "Project Engineer (Civil)"),
    "content writer": ("Copywriter", "Content Specialist", "Content Developer"),
    "customer support executive": ("Customer Service Executive", "Customer Care Executive", "Customer Support Associate"),
}

# How many different searches one run sends to each source.
MAX_SEARCH_TITLES = 8


def same_role_titles(role: str) -> tuple[str, ...]:
    key = " ".join(str(role or "").casefold().split())
    return SAME_ROLE_TITLES.get(key, ())


def search_titles(roles: tuple[str, ...], experience_years: float, limit: int = MAX_SEARCH_TITLES) -> tuple[str, ...]:
    """Search queries for the job sources: the user's roles first, then
    early-career and alternative titles for the same jobs, taking turns
    across roles so every target role gets extra searches."""
    targets = tuple(dict.fromkeys(" ".join(role.split()) for role in roles if role and role.strip()))
    if not targets:
        return ()
    extras: list[list[str]] = []
    for role in targets:
        variants: list[str] = []
        lowered = role.casefold()
        # No "Junior" or "Fresher" prefix on titles that already state a level.
        already_junior = bool(re.search(r"\b(?:junior|fresher|trainee|intern|entry|associate|senior|lead|principal|staff|group|head|director|"
                                        r"chief|vp|vice president|architect|manager)\b", lowered))
        alternatives = list(same_role_titles(role))
        if experience_years < 2 and not already_junior:
            variants.append(f"Junior {role}")
        if alternatives:
            variants.append(alternatives.pop(0))
        if experience_years < 1 and not already_junior:
            variants.append(f"{role} Fresher")
        variants.extend(alternatives)
        extras.append(variants)
    ordered = list(targets)
    for position in range(max((len(item) for item in extras), default=0)):
        for variants in extras:
            if position < len(variants):
                ordered.append(variants[position])
    seen: set[str] = set()
    unique: list[str] = []
    for title in ordered:
        key = title.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(title)
    return tuple(unique[: max(limit, len(targets))])


def related_titles(roles: tuple[str, ...]) -> tuple[str, ...]:
    """Alternative titles for the user's roles, used when ranking results."""
    found: list[str] = []
    targets = {role.casefold() for role in roles}
    for role in roles:
        for title in same_role_titles(role):
            if title.casefold() not in targets:
                found.append(title)
    return tuple(dict.fromkeys(found))


def canonical_title(value: str) -> str:
    """A title as the catalog spells it ("data analyst" -> "Data Analyst"); otherwise as written."""
    text = " ".join(str(value or "").split()).strip(" ,;|")
    if not text:
        return ""
    lookup = {role.casefold(): role for role in ROLE_CATALOG}
    return lookup.get(text.casefold(), text)
