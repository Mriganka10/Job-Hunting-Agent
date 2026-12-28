"""Interview questions for business roles (consulting, research, marketing,
finance, HR, operations, sales).

For these roles the technical-judgment, system-design and troubleshooting
groups of the default bank do not fit; they are replaced by the area's own
group and a business-judgment group. Role, behavioural, stakeholder and
delivery groups stay as they are.
"""

from __future__ import annotations

import re

# Groups of the default bank that a business interview replaces.
REPLACED_TOPICS = frozenset({"technical_judgment", "system_design", "quality_and_incidents"})

_AREA_OF_NAME = {
    "consulting": "consulting", "secondary research": "research", "marketing": "marketing", "finance": "finance",
    "human resources": "hr", "operations": "operations", "sales & business development": "sales",
}
_AREA_PATTERNS = (
    ("research", r"secondary research|market research|research analyst|research associate|industry research"),
    ("consulting", r"consult|strategy"),
    ("marketing", r"marketing|brand|digital market|social media|\bseo\b"),
    ("finance", r"financ|accountant|accounting|invest|equity research|valuation|fp&a|audit|credit analyst|treasury|wealth"),
    ("hr", r"\bhr\b|human resource|talent|recruit|payroll|hrbp"),
    ("operations", r"operations|supply chain|logistic|procure|inventory|warehouse|purchase"),
    ("sales", r"\bsales\b|business development|account manager|key account|inside sales"),
)
# A technical title keeps the default bank even if it also says "operations" or "finance".
_TECH = re.compile(r"\b(?:developer|engineer|programmer|devops|sre|data scientist|software)\b", re.I)

AREA_GROUPS: dict[str, tuple[str, str, list[str]]] = {
    "consulting": ("Case And Problem Solving", "Structured thinking", [
        "A client's profits fell 15% this year. How would you structure the problem before asking for data?",
        "Estimate the yearly market for two-wheeler helmets in India. Talk me through your assumptions.",
        "A retail chain wants to open 50 stores in a new state. What would you analyse before recommending it?",
        "How would you decide whether a mid-sized company should enter a new market or grow in its current one?",
        "The client can fund only one of your three recommendations. How do you prioritise them?",
        "Describe a time you broke a vague problem into parts that could be worked on separately.",
        "A client disagrees with your numbers in a meeting. How do you handle it?",
        "How would you test a hypothesis quickly before building a full analysis?",
        "What makes a one-page summary persuasive to a senior client?",
    ]),
    "research": ("Research And Synthesis", "Sources and synthesis", [
        "How would you size the electric-scooter market in India using only secondary sources?",
        "Which sources would you use to profile a listed company, and how would you check them?",
        "Two reports give very different figures for the same market. What do you do?",
        "How do you decide that a source is reliable enough to quote in a client report?",
        "Walk me through building a competitor comparison for a client in two days.",
        "How do you turn 40 pages of research notes into a two-page summary?",
        "Describe a time you found that a commonly quoted figure was wrong or out of date.",
        "How do you keep track of sources so every number in your report can be checked?",
    ]),
    "marketing": ("Marketing Thinking", "Customers and campaigns", [
        "How would you launch a new snack brand for college students on a small budget?",
        "A campaign has a high click-through rate but few sales. What would you investigate?",
        "How would you choose target segments for a premium fitness app in India?",
        "Which metrics would you track for an Instagram campaign, and which would you ignore?",
        "How would you position a product against a cheaper competitor?",
        "Name a brand you think is marketed well. What exactly does it do right?",
        "How would you split a budget between digital and offline channels?",
        "How would you test two versions of a landing page, and when would you stop the test?",
    ]),
    "finance": ("Finance And Valuation", "Financial reasoning", [
        "Walk me through the three financial statements and how ₹10 lakh of depreciation flows through them.",
        "How would you value a company that is not listed?",
        "Which ratios would you check first to judge whether a company can repay a loan?",
        "What happens to free cash flow when a company builds up inventory quickly?",
        "Explain the difference between EBITDA, operating profit and net profit.",
        "How would you build a simple budget for a new business unit?",
        "If interest rates rise, how might that affect a company you follow?",
        "Pitch a company you follow. What is the main risk to your view?",
    ]),
    "hr": ("People And HR Practice", "Hiring and people", [
        "How would you reduce the time to hire for a role that has been open for three months?",
        "Attrition in one team is twice the company average. How would you find out why?",
        "Walk me through planning a campus hiring drive for 50 freshers.",
        "How would you handle an employee's complaint about their manager?",
        "What should a good onboarding plan include for a new joiner's first 30 days?",
        "How would you measure whether a training programme worked?",
        "A manager wants to hire someone above the approved salary band. What do you do?",
        "Which HR metrics would you report to leadership each month, and why?",
    ]),
    "operations": ("Operations And Process", "Process and supply chain", [
        "A warehouse keeps missing its dispatch deadlines. How would you find the cause?",
        "How would you decide how much safety stock to keep for a fast-moving product?",
        "How would you choose between two suppliers with different prices and reliability?",
        "How would you map and improve a process that has too many hand-offs?",
        "Which KPIs would you track for a last-mile delivery operation?",
        "Demand for a product doubles in the festival season. How would you plan for it?",
        "How would you cut logistics cost without hurting delivery times?",
        "Tell me about a time you made a routine task faster or less error-prone.",
    ]),
    "sales": ("Sales And Business Development", "Pipeline and clients", [
        "How would you find and qualify new business customers for a B2B product?",
        "A customer says your price is too high. How do you respond?",
        "How do you plan your week to meet a monthly target?",
        "Tell me about a time you persuaded someone who first said no.",
        "How would you grow revenue from an existing key account?",
        "Which numbers in a sales pipeline do you watch most closely?",
        "How do you follow up with a lead that has gone quiet?",
        "What would you do in your first month in a new sales territory?",
    ]),
}

BUSINESS_JUDGMENT = ("Analysis And Business Judgment", "Business judgment", [
    "Tell me about a time you used data to change a decision.",
    "How do you check your own analysis for mistakes before you share it?",
    "How would you build an Excel model that someone else can understand and update?",
    "When have you had to make a recommendation with incomplete information?",
    "How do you decide which numbers matter most in a report for a senior manager?",
    "Explain a finding from one of your projects to someone with no background in it.",
    "A deadline forced you to simplify your work. What did you leave out, and why?",
    "How do you keep up with your industry? Name one recent change and why it matters.",
])


def business_area(roles: tuple[str, ...], area: str = "") -> str:
    """The business area key for these roles, or "" for technical and other roles."""
    named = _AREA_OF_NAME.get(" ".join(str(area or "").split()).casefold(), "")
    if named:
        return named
    title = " ".join(roles)
    if not title or _TECH.search(title):
        return ""
    for key, pattern in _AREA_PATTERNS:
        if re.search(pattern, title, re.I):
            return key
    return ""
