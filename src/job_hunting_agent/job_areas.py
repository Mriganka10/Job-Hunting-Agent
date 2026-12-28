"""Job areas: the broad field a candidate wants to work in.

A job area ("Consulting", "Secondary Research", "Finance") sits beside the
target roles. It puts that area's roles first in the role picker, steers the
mock test and interview questions to the area, and adds the area's words to
the resume check. MBA specialisations (Finance, Marketing, HR, Operations,
Business Analytics, Research) each have an area.
"""

from __future__ import annotations

# area -> roles offered first in the picker (catalog titles).
# Order inside an area is roughly how often campus and entry-level roles use it.
JOB_AREAS: dict[str, tuple[str, ...]] = {
    "Consulting": (
        "Associate Consultant", "Business Analyst", "Management Consultant", "Strategy Analyst", "Consulting Analyst",
        "Strategy Consultant", "Business Consultant", "Management Trainee", "Research Analyst",
    ),
    "Secondary Research": (
        "Research Analyst", "Secondary Research Analyst", "Market Research Analyst", "Research Associate",
        "Market Research Associate", "Business Research Analyst", "Industry Research Analyst",
        "Competitive Intelligence Analyst", "Knowledge Analyst",
    ),
    "Analytics": (
        "Business Analyst", "Data Analyst", "Business Analytics Associate", "Business Intelligence Analyst",
        "Analytics Consultant", "Product Analyst", "Marketing Analyst", "MIS Analyst", "Decision Scientist",
    ),
    "Marketing": (
        "Marketing Executive", "Assistant Brand Manager", "Brand Manager", "Digital Marketing Executive",
        "Product Marketing Manager", "Marketing Analyst", "Marketing Manager", "Category Manager",
        "Social Media Manager", "Market Research Analyst",
    ),
    "Finance": (
        "Financial Analyst", "Corporate Finance Analyst", "FP&A Analyst", "Investment Banking Analyst",
        "Equity Research Analyst", "Credit Analyst", "Risk Analyst", "Treasury Analyst", "Wealth Manager",
        "Relationship Manager", "Accountant",
    ),
    "Human Resources": (
        "HR Executive", "HR Generalist", "Talent Acquisition Specialist", "HR Business Partner", "Recruiter",
        "Compensation and Benefits Analyst", "Learning and Development Specialist", "HR Operations Executive",
        "Payroll Executive", "Management Trainee",
    ),
    "Operations": (
        "Operations Executive", "Operations Analyst", "Supply Chain Analyst", "Operations Manager",
        "Procurement Analyst", "Demand Planner", "Logistics Coordinator", "Purchase Executive",
        "Process Improvement Analyst", "Project Coordinator",
    ),
    "Sales & Business Development": (
        "Business Development Executive", "Sales Executive", "Key Account Manager", "Inside Sales Representative",
        "Account Manager", "Area Sales Manager", "Business Development Manager",
    ),
    "Product Management": (
        "Associate Product Manager", "Product Manager", "Product Analyst", "Product Owner", "Business Analyst",
    ),
    "Software & IT": (
        "Software Engineer", "Software Developer", "Full Stack Developer", "Backend Developer", "Frontend Developer",
        "Java Developer", "Python Developer", "QA Engineer", "DevOps Engineer", "Cloud Engineer",
    ),
    "Data Science & AI": (
        "Data Scientist", "Machine Learning Engineer", "AI Engineer", "Data Engineer", "Data Analyst",
        "NLP Engineer", "Computer Vision Engineer",
    ),
    "Engineering": (
        "Mechanical Engineer", "Civil Engineer", "Electrical Engineer", "Electronics Engineer", "Production Engineer",
        "Quality Engineer", "Design Engineer",
    ),
    "Design & Creative": (
        "UI/UX Designer", "Graphic Designer", "Product Designer", "Content Writer", "Video Editor",
    ),
    "Healthcare": (
        "Staff Nurse", "Medical Officer", "Pharmacist", "Medical Representative", "Clinical Research Associate",
    ),
    "Education & Training": (
        "Teacher", "Lecturer", "Trainer", "Academic Counsellor", "Instructional Designer",
    ),
    "Customer Support": (
        "Customer Support Executive", "Customer Service Representative", "Customer Success Manager",
        "Technical Support Engineer",
    ),
}

OTHER_AREA = "Other"
AREA_NAMES: tuple[str, ...] = (*JOB_AREAS, OTHER_AREA)

# MBA specialisations and the area each one maps to (shown as a hint in the picker).
MBA_SPECIALISATIONS = {
    "MBA Finance": "Finance", "MBA Marketing": "Marketing", "MBA HR": "Human Resources",
    "MBA Operations": "Operations", "MBA Business Analytics": "Analytics", "MBA Research": "Secondary Research",
}

# Words the resume check and topic choice look for in each area.
AREA_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Consulting": ("problem solving", "stakeholder management", "market sizing", "strategy", "excel", "powerpoint"),
    "Secondary Research": ("secondary research", "desk research", "market research", "report writing", "excel", "data validation"),
    "Analytics": ("sql", "excel", "power bi", "tableau", "python", "dashboard", "statistics"),
    "Marketing": ("marketing", "campaign", "brand", "digital marketing", "seo", "market research", "analytics"),
    "Finance": ("financial modelling", "valuation", "excel", "financial statements", "accounting", "budgeting"),
    "Human Resources": ("recruitment", "talent acquisition", "onboarding", "hr operations", "employee engagement", "payroll"),
    "Operations": ("supply chain", "process improvement", "inventory", "procurement", "excel", "vendor management"),
    "Sales & Business Development": ("sales", "lead generation", "crm", "negotiation", "client relationship"),
    "Product Management": ("product roadmap", "user research", "requirements", "analytics", "agile"),
}


def clean_area(value: object) -> str:
    """The area as stored: a known area name, or the user's own words for Other (max 60 chars)."""
    text = " ".join(str(value or "").split())[:60]
    if not text:
        return ""
    for name in AREA_NAMES:
        if name.casefold() == text.casefold():
            return name
    return text


def area_roles(area: str) -> tuple[str, ...]:
    return JOB_AREAS.get(clean_area(area), ())


def payload() -> dict:
    return {"areas": [{"name": name, "roles": list(roles)} for name, roles in JOB_AREAS.items()],
            "other": OTHER_AREA, "mba": MBA_SPECIALISATIONS}
