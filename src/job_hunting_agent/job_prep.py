"""Prepare a student for one job description (a campus or company JD).

One description, given once (pasted or uploaded as PDF/Word), produces:
  1. matching and missing skills against the student's resume and profile,
  2. likely interview questions for that role,
  3. a mock test and a mock interview for that role (the JD becomes a job the
     practice studios can pick, job id ``jd:jd-<id>``),
  4. a resume tailored to the JD, built only from the student's own resume.
"""

from __future__ import annotations

import re
from typing import Any

MAX_DESCRIPTION_CHARS = 20_000
MIN_DESCRIPTION_CHARS = 80

# Business and campus-placement skills, beside the technical ones the job
# pipeline already knows (portals.JOB_SKILLS). Matched whole-word.
BUSINESS_SKILLS = (
    "Advanced Excel", "Excel", "PowerPoint", "Pivot Tables", "VLOOKUP", "Power BI", "Tableau", "SQL", "Python", "R", "SPSS",
    "Statistics", "Data Analysis", "Financial Modelling", "Financial Modeling", "Valuation", "Financial Analysis",
    "Accounting", "Budgeting", "Forecasting", "Tally", "GST", "Taxation", "Audit", "IFRS", "Ind AS",
    "Market Research", "Secondary Research", "Primary Research", "Desk Research", "Report Writing", "Market Sizing",
    "Competitive Analysis", "Industry Analysis", "Business Research", "Problem Solving", "Stakeholder Management",
    "Project Management", "Presentation Skills", "Communication Skills", "Business Development", "Negotiation",
    "Lead Generation", "B2B Sales", "CRM", "Salesforce", "Recruitment", "Talent Acquisition", "Onboarding", "Payroll",
    "HR Analytics", "Employee Engagement", "Performance Management", "Labour Laws", "Supply Chain",
    "Inventory Management", "Procurement", "Logistics", "Vendor Management", "Six Sigma", "Lean", "SAP", "ERP",
    "Digital Marketing", "SEO", "SEM", "Social Media Marketing", "Google Analytics", "Content Marketing",
    "Brand Management", "Campaign Management", "Product Management", "Agile", "JIRA",
)

_TITLE_LABEL = re.compile(r"^\s*(?:job\s*title|position|role|designation|profile|job\s*role|post)\s*[:\-–]\s*(?P<value>.{3,80})$", re.I | re.M)
_COMPANY_LABEL = re.compile(r"^\s*(?:company(?:\s*name)?|organi[sz]ation|employer|recruiter)\s*[:\-–]\s*(?P<value>.{2,80})$", re.I | re.M)
_ABOUT = re.compile(r"^\s*about\s+(?:the\s+company\s*[:\-–]\s*)?(?P<value>[A-Z][\w&.,' -]{1,60})\s*$", re.M)


def clean_description(text: str) -> str:
    text = re.sub(r"\r\n?", "\n", str(text or ""))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_DESCRIPTION_CHARS]


def guess_title(text: str) -> str:
    """The role named in the description ("Job Title: Associate Consultant"), or ""."""
    from .role_catalog import canonical_title

    match = _TITLE_LABEL.search(text)
    if match:
        return canonical_title(match.group("value").strip(" .:-|"))
    for line in text.splitlines()[:6]:
        line = line.strip(" .:-|•*")
        if 2 <= len(line.split()) <= 7 and re.search(
                r"\b(?:analyst|consultant|associate|executive|manager|engineer|developer|trainee|intern|officer|specialist|scientist|designer)\b",
                line, re.I):
            return canonical_title(line)
    return ""


def guess_company(text: str) -> str:
    match = _COMPANY_LABEL.search(text) or _ABOUT.search(text)
    if not match:
        return ""
    value = match.group("value").strip(" .:-|")
    return "" if value.casefold() in {"us", "the role", "the job", "the company", "you"} else value


def _shown(skill: str, text: str) -> bool:
    return bool(re.search(rf"(?<![\w+#]){re.escape(skill.casefold())}(?![\w+#])", text.casefold()))


def required_skills(description: str) -> list[str]:
    from .portals import job_requirement_skills
    from .resume import canonicalize_skill

    found = [canonicalize_skill(skill) for skill in job_requirement_skills(description)]
    found += [skill for skill in BUSINESS_SKILLS if _shown(skill, description)]
    # "Advanced Excel" covers "Excel"; "Financial Modeling" is the same skill as "Modelling".
    unique: list[str] = []
    for skill in found:
        key = skill.casefold().replace("modeling", "modelling")
        if any(key == other.casefold().replace("modeling", "modelling") for other in unique):
            continue
        unique.append(skill)
    if any(item.casefold() == "advanced excel" for item in unique):
        unique = [item for item in unique if item.casefold() != "excel"]
    return unique[:25]


def analyse(description: str, candidate_skills: list[str], resume_text: str) -> dict[str, Any]:
    """Which of the JD's skills the student's resume or profile shows, and which it does not."""
    evidence = " ".join([resume_text, " ".join(candidate_skills)])
    required = required_skills(description)
    matched = [skill for skill in required if _shown(skill, evidence) or (skill.casefold() == "excel" and _shown("advanced excel", evidence))]
    missing = [skill for skill in required if skill not in matched]
    percent = round(100 * len(matched) / len(required)) if required else 0
    return {"matched": matched, "missing": missing, "match_percent": percent, "required_count": len(required)}


def as_job(record: dict[str, Any]) -> dict[str, Any]:
    """A stored description as a job lead the mock test, interview and resume tools accept."""
    from .portals import _required_experience

    analysis = record.get("analysis") or {}
    description = str(record.get("description") or "")
    return {
        "portal": "jd",
        "source_id": f"jd-{record['id']}",
        "title": record.get("title") or "Role from your job description",
        "company": record.get("company") or "",
        "location": "",
        "url": "",
        "description": description,
        "match_score": int(analysis.get("match_percent") or 0),
        "required_experience": _required_experience(description),
        "additional_skills": [],
        "match_reasons": [],
        "tailored_resume_id": f"jd-{record['id']}",
        "source_metadata": {
            "source_type": "job_description",
            "matched_skills": list(analysis.get("matched") or []),
            "missing_required_skills": list(analysis.get("missing") or []),
        },
    }


def job_id(record_id: int) -> str:
    return f"jd:jd-{int(record_id)}"


def record_id_from_job_id(value: str) -> int | None:
    match = re.fullmatch(r"jd:jd-(\d+)", str(value or "").strip().lower())
    return int(match.group(1)) if match else None


def likely_questions(job: dict[str, Any], *, area: str = "", years: float = 0.0, limit: int = 10) -> list[str]:
    """The questions an interviewer for this JD is most likely to ask."""
    from .interview_job_context import build_job_fit_group, job_interview_focus
    from .interview_questions import build_question_groups, interview_level

    focus = job_interview_focus(job)
    questions = list(build_job_fit_group(focus)["questions"])
    level = interview_level(years, focus["title"])
    groups = build_question_groups((focus["title"],), tuple(focus["skills"]), level, area)
    # Then the first question of each area, role and judgment group, in order.
    preferred = ("area_", "business_judgment", "technical_judgment", "role_evidence", "behavioral", "stakeholder")
    for prefix in preferred:
        for group in groups:
            if str(group.get("topic", "")).startswith(prefix) and group.get("questions"):
                questions.append(group["questions"][0])
    return list(dict.fromkeys(questions))[:limit]
