"""Job families: the equivalent titles of one kind of job at each career level,
and the core skills that jobs in that family usually ask for.

Used in two places:

- Search: a "Principal Product Manager" with 12 years is also searched as
  Group, Senior and Lead Product Manager, Head of Product and Director of
  Product, so the search is not limited to one exact title.
- Matching: postings with those titles count as the same role (slightly below
  the exact title), and a product, marketing, finance, HR, consulting or
  research posting is matched on the words such jobs actually use
  ("roadmap", "stakeholders", "campaigns", "forecasting") instead of only
  on tool names.

Levels by years of experience. A candidate is searched at the levels their
experience falls in, plus the level just below once they have 5+ years:

    0 entry 0-2 · 1 mid 2-5 · 2 senior 5-9 · 3 lead/principal 8-14 · 4 head/director 11+

Only titles are suggested here. Whether a posting's stated experience fits is
still checked by the usual experience rules, so a fresher never sees senior jobs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

LEVEL_YEARS: tuple[tuple[float, float], ...] = ((0, 2), (2, 5), (5, 9), (8, 14), (11, 99))


@dataclass(frozen=True)
class Family:
    key: str
    pattern: re.Pattern[str]  # recognises a title of this family
    levels: tuple[tuple[str, ...], ...]  # titles per level, 0..4
    competencies: tuple[str, ...] = ()  # posting words (regex) that show the core work of the family
    technical: bool = False  # technical families keep strict tool-based skill matching


def _f(key: str, pattern: str, levels: tuple[tuple[str, ...], ...], competencies: tuple[str, ...] = (), technical: bool = False) -> Family:
    return Family(key, re.compile(pattern, re.I), levels, competencies, technical)


# Order matters: the first family whose pattern matches a title wins
# ("Product Designer" is design, "Product Marketing Manager" is marketing).
FAMILIES: tuple[Family, ...] = (
    _f("design", r"\b(?:ui|ux|ui/ux|product|visual|interaction|graphic)\s+designer\b|\bdesign (?:lead|manager|director)\b|\bhead of design\b", (
        ("UI/UX Designer", "Junior UX Designer", "UI Designer", "Graphic Designer"),
        ("UX Designer", "Product Designer", "UI/UX Designer"),
        ("Senior Product Designer", "Senior UX Designer", "Lead Designer"),
        ("Principal Designer", "Design Manager", "Staff Product Designer"),
        ("Head of Design", "Design Director"),
    ), (r"figma", r"wireframes?", r"prototyp\w*", r"user research", r"usability", r"design systems?", r"user flows?", r"interaction design"), technical=False),
    _f("marketing", r"\bmarketing\b|\bbrand (?:manager|executive|lead)\b|\bseo\b|\bsem\b|\bsocial media\b|\bgrowth (?:manager|marketer|lead)\b|\bcontent marketing\b|\bcmo\b", (
        ("Marketing Executive", "Digital Marketing Executive", "Marketing Associate", "Social Media Executive", "SEO Executive",
         "Brand Executive", "Performance Marketing Executive"),
        ("Digital Marketing Specialist", "Marketing Specialist", "Performance Marketing Executive", "Brand Executive", "Assistant Marketing Manager"),
        ("Marketing Manager", "Brand Manager", "Digital Marketing Manager", "Performance Marketing Manager", "Growth Manager", "Product Marketing Manager"),
        ("Senior Marketing Manager", "Senior Brand Manager", "Marketing Lead", "Head of Growth"),
        ("Head of Marketing", "Marketing Director", "VP Marketing", "Chief Marketing Officer"),
    ), (r"campaigns?", r"brand\w*", r"seo", r"sem", r"social media", r"performance marketing", r"google ads", r"meta ads", r"content",
        r"email marketing", r"crm", r"market research", r"go[- ]to[- ]market|\bgtm\b", r"lead generation", r"roi|roas|cac", r"digital marketing")),
    _f("product", r"\bproduct (?:manager|owner|lead|management|head)\b|\bhead of product\b|\bdirector,? (?:of )?product\b|\bvp,? (?:of )?product\b|\bchief product officer\b|\bcpo\b|\bapm\b", (
        ("Associate Product Manager", "Junior Product Manager", "Product Management Associate"),
        ("Product Manager", "Product Owner", "Technical Product Manager"),
        ("Senior Product Manager", "Lead Product Manager", "Product Lead", "Senior Product Owner"),
        ("Principal Product Manager", "Group Product Manager", "Staff Product Manager", "Associate Director Product Management"),
        ("Head of Product", "Director of Product", "Director Product Management", "VP Product", "AVP Product"),
    ), (r"roadmaps?", r"product strategy", r"prioriti[sz]\w*", r"stakeholders?", r"user research|customer research|user interviews?", r"a\s*/\s*b test\w*|experiment\w*",
        r"go[- ]to[- ]market|\bgtm\b", r"product discovery", r"prds?|product requirements?", r"metrics|kpis?|okrs?", r"funnels?|conversion",
        r"retention|engagement", r"product launch\w*|launch\w*", r"agile|scrum|sprints?", r"growth", r"analytics", r"cross[- ]functional")),
    _f("data_science", r"\bdata scien\w*|\bmachine learning\b|\bml engineer\b|\bai(?:/ml)? engineer\b|\bapplied scientist\b|\bhead of ai\b", (
        ("Data Scientist", "Junior Data Scientist", "Associate Data Scientist", "Machine Learning Engineer"),
        ("Data Scientist", "Machine Learning Engineer", "AI Engineer"),
        ("Senior Data Scientist", "Senior Machine Learning Engineer", "Lead Data Scientist"),
        ("Principal Data Scientist", "Staff Machine Learning Engineer", "Data Science Manager"),
        ("Head of Data Science", "Director of Data Science", "Head of AI"),
    ), technical=True),
    _f("analytics", r"\b(?:data|bi|business intelligence|mis|reporting|product|marketing|web) analyst\b|\banalytics (?:lead|manager|associate|consultant)\b|\bhead of analytics\b|\bdirector,? (?:of )?analytics\b", (
        ("Data Analyst", "Junior Data Analyst", "MIS Analyst", "Reporting Analyst", "Data Analytics Associate"),
        ("Data Analyst", "Business Intelligence Analyst", "Analytics Associate", "Product Analyst"),
        ("Senior Data Analyst", "Lead Data Analyst", "Analytics Lead", "Senior Business Intelligence Analyst"),
        ("Analytics Manager", "Senior Analytics Manager", "Principal Data Analyst"),
        ("Head of Analytics", "Director of Analytics", "VP Analytics"),
    ), (r"sql", r"excel", r"power bi", r"tableau", r"dashboards?", r"reporting|reports", r"kpis?|metrics", r"data analysis|analy[sz]\w*", r"python", r"stakeholders?")),
    _f("business_analysis", r"\bbusiness (?:systems )?analyst\b|\bfunctional analyst\b|\bbusiness analysis\b", (
        ("Business Analyst", "Associate Business Analyst", "Junior Business Analyst"),
        ("Business Analyst", "Business Systems Analyst", "Functional Analyst", "IT Business Analyst"),
        ("Senior Business Analyst", "Lead Business Analyst"),
        ("Principal Business Analyst", "Business Analysis Manager"),
        ("Head of Business Analysis", "Director Business Analysis"),
    ), (r"requirements?", r"brds?|frds?", r"user stories", r"stakeholders?", r"process (?:mapping|flows?|improvement)", r"uat", r"sql", r"excel",
        r"jira", r"agile|scrum", r"gap analysis", r"documentation", r"dashboards?|reporting")),
    _f("hr", r"\bhr\b|\bhuman resources?\b|\brecruit\w*\b|\btalent acquisition\b|\bpeople (?:partner|operations)\b|\bchro\b|\bpayroll\b", (
        ("HR Executive", "HR Associate", "Recruiter", "Talent Acquisition Executive", "HR Trainee"),
        ("HR Generalist", "Talent Acquisition Specialist", "Senior HR Executive", "HR Business Partner"),
        ("HR Business Partner", "HR Manager", "Talent Acquisition Lead", "Senior HR Generalist"),
        ("Senior HR Manager", "Senior HR Business Partner", "Talent Acquisition Manager"),
        ("Head of HR", "HR Director", "VP Human Resources", "Chief Human Resources Officer"),
    ), (r"recruit\w*", r"talent acquisition", r"sourcing", r"onboarding", r"payroll", r"hrms|hris", r"employee engagement", r"performance management",
        r"compensation|benefits", r"labou?r laws?|statutory compliance", r"hr operations", r"interviews?", r"policies")),
    _f("consulting", r"\bconsult(?:ant|ing)\b|\bengagement manager\b|\bpartner\b", (
        ("Associate Consultant", "Consulting Analyst", "Business Analyst Consulting"),
        ("Consultant", "Associate Consultant", "Senior Analyst Consulting"),
        ("Senior Consultant", "Consulting Manager", "Engagement Manager"),
        ("Senior Manager Consulting", "Principal Consultant", "Associate Director Consulting"),
        ("Director Consulting", "Partner Consulting"),
    ), (r"clients?", r"stakeholders?", r"strategy", r"market sizing", r"due diligence", r"business cases?", r"secondary research|market research",
        r"powerpoint|presentations?", r"excel", r"problem[- ]solving", r"process improvement", r"recommendations?")),
    _f("research", r"\b(?:research|equity research|market research|secondary research|business research|industry research|knowledge) (?:analyst|associate|manager|lead)\b|\bhead of research\b", (
        ("Research Analyst", "Research Associate", "Secondary Research Analyst", "Market Research Analyst", "Business Research Analyst"),
        ("Research Analyst", "Senior Research Associate", "Market Research Analyst", "Industry Research Analyst"),
        ("Senior Research Analyst", "Research Lead", "Research Manager"),
        ("Research Manager", "Associate Director Research"),
        ("Head of Research", "Director of Research"),
    ), (r"secondary research", r"primary research", r"market research", r"industry (?:research|analysis)", r"competitive (?:analysis|intelligence)",
        r"report writing|reports?", r"excel", r"powerpoint", r"databases?", r"company profiles?", r"market sizing", r"data collection")),
    _f("finance", r"\bfinanc\w*\b|\bfp&a\b|\baccount(?:ant|s)\b|\bcontroller\b|\bcfo\b|\btreasury\b|\bcredit analyst\b|\binvestment\b", (
        ("Financial Analyst", "Finance Executive", "Accounts Executive", "Finance Associate", "Junior Financial Analyst"),
        ("Financial Analyst", "FP&A Analyst", "Senior Accountant", "Finance Analyst"),
        ("Senior Financial Analyst", "Finance Manager", "FP&A Manager", "Assistant Finance Manager"),
        ("Senior Finance Manager", "Financial Controller", "Associate Director Finance"),
        ("Head of Finance", "Finance Director", "VP Finance", "Chief Financial Officer"),
    ), (r"financial model\w*", r"fp&a", r"budget\w*", r"forecast\w*", r"variance", r"valuations?", r"excel", r"ifrs|gaap|ind as", r"reconciliations?",
        r"\bmis\b", r"tally", r"sap", r"audit\w*", r"tax\w*|gst", r"p&l|profit and loss", r"balance sheets?|financial statements?")),
    _f("sales", r"\bsales\b|\bbusiness development\b|\baccount (?:executive|manager)\b|\bkey account\b|\brelationship manager\b", (
        ("Sales Executive", "Business Development Executive", "Inside Sales Executive", "Sales Associate"),
        ("Senior Business Development Executive", "Account Executive", "Key Account Executive", "Senior Sales Executive"),
        ("Business Development Manager", "Sales Manager", "Key Account Manager", "Area Sales Manager"),
        ("Senior Sales Manager", "Regional Sales Manager", "Senior Business Development Manager"),
        ("Head of Sales", "Sales Director", "VP Sales", "National Sales Manager"),
    ), (r"lead generation|leads", r"pipeline", r"crm|salesforce|hubspot", r"negotiat\w*", r"b2b|b2c", r"client acquisition|new clients?", r"revenue",
        r"targets?|quotas?", r"cold call\w*", r"closing|deals?", r"account management")),
    _f("operations", r"\boperations?\b|\bsupply chain\b|\blogistics\b|\bprocurement\b|\bprocess (?:analyst|manager|improvement)\b", (
        ("Operations Executive", "Operations Associate", "Operations Analyst", "Supply Chain Executive"),
        ("Operations Analyst", "Senior Operations Executive", "Supply Chain Analyst", "Process Analyst"),
        ("Operations Manager", "Supply Chain Manager", "Process Improvement Manager"),
        ("Senior Operations Manager", "Operations Lead"),
        ("Head of Operations", "Director of Operations", "VP Operations"),
    ), (r"process improvement", r"supply chain", r"logistics", r"vendors?", r"inventory", r"\bsops?\b", r"lean|six sigma", r"kpis?|slas?", r"excel",
        r"procurement", r"cost (?:reduction|optimi[sz]ation)", r"planning")),
    _f("customer_success", r"\bcustomer success\b|\bcustomer support\b|\bcustomer service\b|\bclient success\b", (
        ("Customer Success Associate", "Customer Support Executive", "Customer Service Executive"),
        ("Customer Success Manager", "Account Manager", "Customer Success Executive"),
        ("Senior Customer Success Manager", "Customer Success Lead"),
        ("Customer Success Team Lead", "Manager Customer Success"),
        ("Head of Customer Success", "Director Customer Success"),
    ), (r"onboarding", r"retention", r"churn", r"nps|csat", r"account management", r"renewals?", r"crm", r"escalations?", r"customer (?:relationships?|experience)")),
    _f("project", r"\bproject (?:manager|coordinator|lead|associate)\b|\bprogram(?:me)? manager\b|\bscrum master\b|\bdelivery manager\b|\bpmo\b", (
        ("Project Coordinator", "Associate Project Manager", "Project Associate"),
        ("Project Manager", "Scrum Master", "Project Lead"),
        ("Senior Project Manager", "Program Manager", "Delivery Manager"),
        ("Senior Program Manager", "Senior Delivery Manager", "PMO Lead"),
        ("Head of PMO", "Director of Program Management"),
    ), (r"project plan\w*", r"stakeholders?", r"risk management|risks?", r"agile|scrum", r"jira", r"pmp|prince2", r"delivery", r"budgets?", r"timelines?|schedules?",
        r"status reports?|reporting", r"resource planning")),
    _f("software", r"\b(?:software|backend|back-end|frontend|front-end|full[- ]stack|web|mobile|android|ios|java|python|\.net|react|node(?:\.js)?) (?:engineer|developer)\b|\bsde\b|\bengineering manager\b|\bstaff engineer\b|\bprincipal engineer\b", (
        ("Software Engineer", "Associate Software Engineer", "Software Developer", "Junior Software Developer"),
        ("Software Engineer", "Software Developer", "Software Development Engineer"),
        ("Senior Software Engineer", "Lead Software Engineer", "Senior Software Developer"),
        ("Staff Software Engineer", "Principal Software Engineer", "Engineering Manager", "Software Architect"),
        ("Director of Engineering", "Head of Engineering", "VP Engineering"),
    ), technical=True),
)


def _key(title: str) -> str:
    return " ".join(str(title or "").casefold().split())


@lru_cache(maxsize=2048)
def family_of(title: str) -> Family | None:
    text = _key(title)
    if not text:
        return None
    for family in FAMILIES:
        if family.pattern.search(text):
            return family
    for family in FAMILIES:  # a title written exactly as one of the ladder titles
        if any(_key(item) == text for level in family.levels for item in level):
            return family
    return None


def levels_for(years: float) -> tuple[int, ...]:
    """Levels a candidate is searched at: those their years fall in, plus one below from 5 years on."""
    years = max(0.0, float(years or 0))
    inside = [index for index, (low, high) in enumerate(LEVEL_YEARS) if low <= years < high] or [len(LEVEL_YEARS) - 1]
    if years >= 5 and min(inside) > 0:
        inside.insert(0, min(inside) - 1)
    return tuple(sorted(set(inside)))


def _interleave(groups: list[tuple[str, ...]]) -> list[str]:
    out: list[str] = []
    for position in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if position < len(group) and _key(group[position]) not in {_key(item) for item in out}:
                out.append(group[position])
    return out


def family_search_titles(roles: tuple[str, ...], years: float) -> tuple[str, ...]:
    """Equivalent titles to search for the candidate's roles at their level, most fitting level first."""
    chosen = levels_for(years)
    # The level that holds the candidate's years first, the level below last.
    contains = lambda level: LEVEL_YEARS[level][0] <= years < LEVEL_YEARS[level][1]  # noqa: E731
    order = sorted(chosen, key=lambda level: (not contains(level), level if contains(level) else -level))
    groups: list[tuple[str, ...]] = []
    for role in roles:
        family = family_of(role)
        if family:
            groups.extend(family.levels[level] for level in order)
    targets = {_key(role) for role in roles}
    return tuple(title for title in _interleave(groups) if _key(title) not in targets)


def family_related_titles(roles: tuple[str, ...], years: float) -> tuple[str, ...]:
    """Titles that count as the same role when matching postings (search levels plus the level below)."""
    chosen = set(levels_for(years))
    if chosen and min(chosen) > 0:
        chosen.add(min(chosen) - 1)
    found: list[str] = []
    targets = {_key(role) for role in roles}
    for role in roles:
        family = family_of(role)
        if family:
            for level in sorted(chosen, reverse=True):
                found.extend(title for title in family.levels[level] if _key(title) not in targets)
    return tuple(dict.fromkeys(found))


@lru_cache(maxsize=256)
def _competency_patterns(key: str) -> tuple[re.Pattern[str], ...]:
    family = next(item for item in FAMILIES if item.key == key)
    return tuple(re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.I) for pattern in family.competencies)


def candidate_families(roles: tuple[str, ...]) -> tuple[Family, ...]:
    """Non-technical families of the candidate's target roles (technical ones keep tool-based matching)."""
    found: list[Family] = []
    for role in roles:
        family = family_of(role)
        if family and not family.technical and family.competencies and family not in found:
            found.append(family)
    return tuple(found)


def competency_fit(families: tuple[Family, ...], text: str) -> float:
    """How much of a family's core work a posting describes: 4 or more core terms is a full match."""
    best = 0.0
    for family in families:
        hits = sum(1 for pattern in _competency_patterns(family.key) if pattern.search(text))
        best = max(best, min(1.0, hits / 4))
    return best
