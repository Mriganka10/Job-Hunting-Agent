"""Pull Name, Email, Phone and Skills out of a parsed resume for the dashboard form.

Used by "Fill from my resume" (``POST /api/resume/extract``). Every value is
read from the resume text; nothing is guessed. A field that cannot be found is
returned empty and listed in ``missing`` so the user fills it in.
"""

from __future__ import annotations

import re
from typing import Any

from .resume import KNOWN_SKILLS, ROLE_HINTS, SECTION_ALIASES, Resume, _heading_key
from .role_catalog import roles_from_resume

_EMAIL_RE = re.compile(r"(?<![\w.+-])([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})(?![\w-])")
_PHONE_RE = re.compile(r"(?<![\w/])(\+?\(?\d[\d\s().-]{8,18}\d)(?![\w/])")
_PHONE_LABEL_RE = re.compile(r"\b(?:phone|mobile|mob|cell|tel|telephone|contact|ph)\b\.?\s*(?:no\.?|number)?\s*[:\-–]?", re.I)
_NAME_LABEL_RE = re.compile(r"^\s*(?:full\s+)?name\s*[:\-–]\s*(.+)$", re.I)
_YEAR_RANGE_RE = re.compile(r"^\s*(?:19|20)\d{2}\s*(?:-|–|—|to)\s*(?:(?:19|20)\d{2}|present|current)\s*$", re.I)
_DATE_RE = re.compile(r"^\s*\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\s*$")

# Words that mark a line as a heading, job title or document label, not a name.
_NOT_NAME_WORDS = {
    "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective", "contact", "address",
    "engineer", "developer", "analyst", "manager", "scientist", "consultant", "designer", "intern",
    "student", "fresher", "graduate", "executive", "specialist", "lead", "architect", "officer",
    "teacher", "professor", "lecturer", "accountant", "associate", "trainee", "administrator",
    "university", "college", "institute", "school", "technologies", "solutions", "limited", "ltd",
    "pvt", "inc", "llc", "india", "skills", "education", "experience", "projects", "certifications",
    "linkedin", "github", "portfolio", "email", "phone", "mobile",
}


def extract_profile_details(resume: Resume) -> dict[str, Any]:
    text = resume.text or ""
    lines = [line.strip() for line in text.splitlines()]
    name = extract_name(lines)
    email = extract_email(text)
    phone = extract_phone(lines)
    skills = list(resume.inferred_skills)
    details = {
        "name": name,
        "email": email,
        "phone": phone,
        "skills": skills,
        "roles": roles_from_resume(resume),
    }
    labels = {"name": "Name", "email": "Email", "phone": "Phone", "skills": "Skills"}
    details["found"] = [label for key, label in labels.items() if details[key]]
    details["missing"] = [label for key, label in labels.items() if not details[key]]
    return details


def extract_email(text: str) -> str:
    for match in _EMAIL_RE.finditer(text or ""):
        value = match.group(1).strip(".").lower()
        # Skip image names and similar that look like addresses ("logo@2x.png").
        if re.search(r"\.(?:png|jpe?g|gif|svg|webp)$", value):
            continue
        return value
    return ""


def extract_phone(lines: list[str]) -> str:
    candidates: list[tuple[int, int, str]] = []
    for index, line in enumerate(lines[:60]):
        labelled = bool(_PHONE_LABEL_RE.search(line))
        for match in _PHONE_RE.finditer(line):
            raw = match.group(1).strip()
            if _YEAR_RANGE_RE.match(raw) or _DATE_RE.match(raw):
                continue
            digits = re.sub(r"\D", "", raw)
            if not 10 <= len(digits) <= 13:
                continue
            # A run of four-digit years ("2019 2021 2023") is not a phone number.
            if re.fullmatch(r"(?:(?:19|20)\d{2}\s*){3,}", raw):
                continue
            # Prefer labelled numbers near the top of the resume.
            candidates.append((0 if labelled else 1, index, _format_phone(raw)))
    if not candidates:
        return ""
    candidates.sort()
    return candidates[0][2]


def _format_phone(raw: str) -> str:
    value = re.sub(r"\s+", " ", raw).strip(" .-")
    digits = re.sub(r"\D", "", value)
    # 10-digit Indian mobile written without separators: show it as +91 XXXXX XXXXX.
    if len(digits) == 10 and digits[0] in "6789" and not value.startswith("+"):
        return f"+91 {digits[:5]} {digits[5:]}"
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"+91 {digits[2:7]} {digits[7:]}"
    return value if value.startswith("+") or "(" in value else value


def extract_name(lines: list[str]) -> str:
    # 1. An explicit "Name: ..." line.
    for line in lines[:25]:
        match = _NAME_LABEL_RE.match(line)
        if match:
            candidate = _clean_name(match.group(1))
            # A labelled value is a name even when typed in lower case.
            if _plausible_name(candidate, require_capitals=False):
                return _display_name(candidate)
    # 2. The first name-like line at the top, before the first section heading.
    heading_keys = {_heading_key(alias) for names in SECTION_ALIASES.values() for alias in names}
    seen = 0
    for line in lines:
        if not line:
            continue
        seen += 1
        if seen > 12:
            break
        if _heading_key(line) in heading_keys:
            break
        # Headers often hold "Name | Title | City" on one line.
        for part in re.split(r"\s*[|•·,–—]\s*|\s{3,}", line):
            candidate = _clean_name(part)
            if _plausible_name(candidate):
                return _display_name(candidate)
    return ""


def _clean_name(value: str) -> str:
    value = _EMAIL_RE.sub(" ", value)
    value = re.sub(r"https?://\S+|www\.\S+", " ", value)
    value = re.sub(r"\s+", " ", value).strip(" .,:;-–|")
    # "J O H N  S M I T H" (letter-spaced headers) -> "JOHN SMITH".
    if re.fullmatch(r"(?:[A-Za-z] ){3,}[A-Za-z](?:\s{2,}(?:[A-Za-z] )+[A-Za-z])*", value):
        value = " ".join(part.replace(" ", "") for part in re.split(r"\s{2,}", value))
    return value


def _plausible_name(value: str, require_capitals: bool = True) -> bool:
    if not value or len(value) > 50:
        return False
    words = value.split()
    if not 2 <= len(words) <= 4:
        return False
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z.'-]*", word) for word in words):
        return False
    lowered = {word.lower().strip(".") for word in words}
    if lowered & _NOT_NAME_WORDS:
        return False
    if value.lower() in ROLE_HINTS or value.lower() in KNOWN_SKILLS:
        return False
    if not require_capitals:
        return True
    # Names are written in Title Case or ALL CAPS ("Priya Sharma", "PRIYA SHARMA").
    return all(word[0].isupper() for word in words if len(word) > 1 or word.isalpha())


def _display_name(value: str) -> str:
    if value.isupper() or value.islower():
        return " ".join(part[:1].upper() + part[1:].lower() for part in value.split())
    return value
