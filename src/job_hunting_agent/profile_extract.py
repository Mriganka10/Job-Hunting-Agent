"""Read the dashboard fields from a resume ("Fill from my resume").

Every value is copied from the resume as the person wrote it: the name keeps
its spelling and capitals, the phone number keeps its spacing, and skills are
the items of the resume's own Skills section. Nothing is guessed: a field the
resume does not show is returned empty and listed in ``missing``.

Fields: name, email, phone, skills, target roles, years of experience,
LinkedIn and Naukri profile links (also from clickable links in PDF and Word
files) and the city in the contact details.

The ATS parser (``resume.parse_resume``) normalises text for scoring (for
example "scikit-learn" casing). This module reads the file again with only
light clean-up, so the values match the page.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .models import Resume
from .resume import KNOWN_SKILLS, SECTION_ALIASES, _heading_key, extract_sections

# ------------------------------------------------------------------ patterns
_EMAIL_RE = re.compile(r"(?<![\w.+-])([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})(?![\w-])")
# A phone number: optional +country code or brackets, then digits with spaces,
# dots, dashes or brackets. "/" and "," end a number ("98300 12345 / 98765 43210").
_PHONE_RE = re.compile(r"(?<![\w+(])((?:\(\s*\+?\d{1,4}\s*\)|\+\s?\d{1,4})?[\s.-]*\(?\d[\d\s().-]{6,18}\d)(?![\w])")
_PHONE_LABEL_RE = re.compile(
    r"\b(?:phone|mobile|mob|cell|tel|telephone|contact(?:\s*no)?|ph|whatsapp|m)\b\.?\s*(?:no\.?|number|#)?\s*[:\-–.]?\s*$", re.I)
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s|,;<>\"')]+|(?<![\w.@/])(?:[a-z0-9-]+\.)*(?:linkedin\.com|naukri\.com)/[^\s|,;<>\"')]+", re.I)
_NAME_LABEL_RE = re.compile(r"^\s*(?:full\s+|candidate(?:'s)?\s+)?name\s*[:\-–]\s*(.+)$", re.I)
_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4, "may": 5,
    "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_NAME = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DATE = rf"(?:{_MONTH_NAME}\.?\s*['’]?\s*(?:19|20)?\d{{2}}|\d{{1,2}}\s*[/.-]\s*(?:19|20)\d{{2}}|(?:19|20)\d{{2}}\s*[/.-]\s*\d{{1,2}}(?!\d)|(?:19|20)\d{{2}})"
_PRESENT = r"(?:present|current(?:ly)?|now|till\s+(?:date|now)|to\s+date|ongoing|today)"
_RANGE_RE = re.compile(rf"({_DATE})\s*(?:-|–|—|to|till|until|~)\s*({_DATE}|{_PRESENT})", re.I)
_WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                 "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20}
_STATED_YEARS_RE = re.compile(
    r"(?<![\w.])(\d{1,2}(?:\.\d{1,2})?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty)"
    r"\s*\+?\s*(?:\(\s*\d+\s*\)\s*)?(?:years?|yrs?)(?:\s*(?:and|&)?\s*(\d{1,2})\s*months?)?"
    r"(?:\s+(?:of|in|across))?(?:\s+[\w&/-]+){0,4}?\s+(?:experience|exp\b|work experience|industry experience)",
    re.I,
)
_STATED_MONTHS_RE = re.compile(r"(?<![\w.])(\d{1,2})\s*\+?\s*months?(?:\s+(?:of|in))?(?:\s+[\w&/-]+){0,3}?\s+(?:experience|exp\b|internship experience)", re.I)
_FRESHER_RE = re.compile(
    r"\b(?:fresher|fresh graduate|recent graduate|final[- ]year|pursuing|undergraduate student|"
    r"(?:b\.?\s?tech|b\.?\s?e|bca|mca|mba|b\.?\s?sc|m\.?\s?sc|b\.?\s?com)\s+student|"
    r"start(?:ing)? my (?:professional )?career|begin my career|entry[- ]level)\b", re.I)
_INTERN_RE = re.compile(r"\b(?:intern|internship|interns|summer trainee|apprentice(?:ship)?)\b", re.I)

# Words that show a line is not a person's name.
_NOT_NAME_WORDS = {
    "resume", "curriculum", "vitae", "cv", "biodata", "bio-data", "profile", "summary", "objective", "contact",
    "address", "engineer", "developer", "analyst", "manager", "scientist", "consultant", "designer", "intern",
    "student", "fresher", "graduate", "executive", "specialist", "lead", "architect", "officer", "teacher",
    "professor", "lecturer", "accountant", "associate", "trainee", "administrator", "nurse", "doctor",
    "university", "college", "institute", "school", "technologies", "solutions", "limited", "ltd", "pvt",
    "private", "inc", "llc", "india", "skills", "education", "experience", "projects", "certifications",
    "linkedin", "github", "portfolio", "email", "e-mail", "phone", "mobile", "references", "declaration",
    "page", "personal", "details", "information", "career", "professional", "senior", "junior", "head",
    "director", "coordinator", "assistant", "technician", "operator", "representative", "agent", "writer",
}
_HONORIFICS = re.compile(r"^(?:mr|mrs|ms|miss|shri|smt|sri)\.?\s+", re.I)
# Category labels inside a Skills section ("Programming: ...", "Tools | ...").
_SKILL_LABEL_WORDS = {
    "languages", "language", "programming", "programming languages", "frameworks", "framework", "libraries",
    "library", "tools", "tool", "databases", "database", "cloud", "platforms", "platform", "technologies",
    "technology", "web", "web technologies", "frontend", "backend", "devops", "testing", "others", "other",
    "soft skills", "technical skills", "skills", "core skills", "key skills", "operating systems", "os",
    "ide", "ides", "version control", "data", "analytics", "ml", "ai", "bi tools", "visualization",
    "visualisation", "methodologies", "concepts", "domain", "software", "packages", "office", "design",
    "mobile", "scripting", "big data", "data science", "machine learning", "deep learning",
}
_PROFICIENCY_RE = re.compile(
    r"\s*(?:\((?:basic|basics|beginner|elementary|intermediate|advanced|expert|proficient|good|excellent|"
    r"working knowledge|familiar|fluent|native|\d+(?:\.\d+)?\s*(?:\+\s*)?(?:years?|yrs?|months?))\)|"
    r"[-–:]\s*(?:basic|beginner|intermediate|advanced|expert|proficient)\b.*)$",
    re.I,
)
_SPOKEN_LANGUAGES = {
    "english", "hindi", "bengali", "bangla", "tamil", "telugu", "marathi", "gujarati", "kannada", "malayalam",
    "punjabi", "urdu", "odia", "oriya", "assamese", "french", "german", "spanish", "mandarin", "japanese",
    "arabic", "russian", "portuguese", "italian", "korean", "sanskrit", "nepali",
}
_ROLE_NOUN_RE = re.compile(
    r"\b(?:engineer|developer|analyst|scientist|manager|designer|architect|administrator|admin|accountant|"
    r"consultant|executive|specialist|recruiter|writer|editor|teacher|lecturer|professor|nurse|pharmacist|"
    r"auditor|officer|associate|lead|tester|programmer|owner|master|counsel|lawyer|advocate|technician|"
    r"coordinator|assistant|representative|strategist|marketer|economist|statistician|researcher|"
    r"physiotherapist|therapist|dietitian|doctor|physician|surgeon|dentist|chef|trainer|counsellor|"
    r"counselor|planner|controller|supervisor|operator|agent|head|director|banker|underwriter|actuary|"
    r"secretary|receptionist|clerk|mechanic|electrician|driver|pilot|steward|curator|librarian|"
    r"photographer|animator|illustrator|artist|journalist|reporter|translator|interpreter|tutor|"
    r"instructor|educator|principal|partner|founder|intern|trainee|fellow|expert|practitioner)s?\b",
    re.I,
)


@dataclass(frozen=True)
class _Text:
    text: str
    lines: list[str]
    sections: dict[str, str]
    links: list[str]
    # Lines near the top of page 1 in visual order, and the largest-type lines
    # there (designed templates put the name last in the text layer).
    header: tuple[str, ...] = ()
    big_lines: tuple[str, ...] = ()


# ------------------------------------------------------------------ entry points
def extract_profile(path: str | Path, resume: Resume | None = None, *, today: date | None = None) -> dict[str, Any]:
    """Fields for the dashboard form, read from the resume file at ``path``."""
    path = Path(path)
    raw = _read_raw_text(path, resume)
    header, big = read_layout_header(path)
    return _extract(_prepare(raw, read_links(path), header=header, big_lines=big), today=today)


def extract_profile_details(resume: Resume, *, path: str | Path | None = None, today: date | None = None) -> dict[str, Any]:
    """Same as ``extract_profile`` for an already parsed resume."""
    file_path = Path(path or resume.path or "")
    if file_path.is_file():
        return extract_profile(file_path, resume, today=today)
    return _extract(_prepare(resume.text or "", []), today=today)


# ------------------------------------------------------------------ reading
def _clean_line(line: str) -> str:
    line = unicodedata.normalize("NFKC", line).replace("\u00ad", "").replace("\u200b", "")
    line = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "•", line)
    line = re.sub(r"[\uf0b7\uf0a7\uf076\uf0d8\uf0fc\u2022\u25cf\u25aa\u25a0\u2023\u2043\u27a2\u2756\u25e6]", "•", line)
    line = line.replace("\t", " ").replace("\u00a0", " ")
    return re.sub(r"[ ]{2,}", "  ", line).rstrip()


def _repair_letter_spacing(line: str) -> str:
    """"S N E H A   A G A R W A L" -> "SNEHA AGARWAL"."""
    stripped = line.strip()
    if re.fullmatch(r"(?:[A-Za-z] ){2,}[A-Za-z](?:\s{2,}(?:[A-Za-z] )+[A-Za-z])*", stripped):
        return " ".join(part.replace(" ", "") for part in re.split(r"\s{2,}", stripped))
    return line


def _read_raw_text(path: Path, resume: Resume | None) -> str:
    from . import resume as resume_module

    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            return resume_module._read_pdf_with_method(path)[0]
        if suffix == ".docx":
            return _read_docx_with_boxes(path)
        if suffix in {".txt", ".md"}:
            return path.read_text(encoding="utf-8", errors="replace")
    except ValueError:
        raise
    except Exception:
        pass
    return resume.text if resume else ""


def _read_docx_with_boxes(path: Path) -> str:
    """Word text in reading order, plus text boxes (designed templates put the name in one)."""
    from . import resume as resume_module

    text = resume_module._read_docx(path)
    try:
        from docx import Document

        document = Document(str(path))
        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        boxes: list[str] = []
        for box in document.element.body.iter(f"{namespace}txbxContent"):
            for paragraph in box.iter(f"{namespace}p"):
                value = "".join(node.text or "" for node in paragraph.iter(f"{namespace}t")).strip()
                if value and value not in boxes:
                    boxes.append(value)
        missing = [value for value in boxes if value not in text]
        if missing:
            text = "\n".join(missing) + "\n" + text
    except Exception:
        pass
    return text


def read_links(path: str | Path) -> list[str]:
    """Clickable link targets in a PDF or Word file (the text may just say "LinkedIn")."""
    path = Path(path)
    links: list[str] = []
    try:
        if path.suffix.lower() == ".pdf":
            import pymupdf

            with pymupdf.open(str(path)) as document:
                for page in document:
                    for link in page.get_links():
                        uri = str(link.get("uri") or "").strip()
                        if uri:
                            links.append(uri)
        elif path.suffix.lower() == ".docx":
            from docx import Document

            document = Document(str(path))
            parts = [document.part]
            for section in document.sections:
                for part_owner in (section.header, section.footer):
                    try:
                        parts.append(part_owner.part)
                    except Exception:
                        pass
            for part in parts:
                for rel in part.rels.values():
                    if "hyperlink" in str(rel.reltype) and rel.is_external:
                        links.append(str(rel.target_ref).strip())
    except Exception:
        return links
    return list(dict.fromkeys(links))


def read_layout_header(path: str | Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Top-of-page lines of a PDF in visual order, and its largest-type lines.

    Canva and other designed templates often store the name and contact
    details last in the text layer even though they are printed at the top.
    Reading the page geometry puts them back where a reader sees them.
    """
    path = Path(path)
    if path.suffix.lower() == ".docx":
        return (), _docx_big_lines(path)
    if path.suffix.lower() != ".pdf":
        return (), ()
    try:
        import pymupdf

        with pymupdf.open(str(path)) as document:
            if not document.page_count:
                return (), ()
            page = document[0]
            height = float(page.rect.height) or 1.0
            rows: list[tuple[float, float, float, str]] = []
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    spans = [span for span in line.get("spans", []) if str(span.get("text", "")).strip()]
                    if not spans:
                        continue
                    text = _repair_letter_spacing(_clean_line("".join(str(span["text"]) for span in spans))).strip()
                    if not text:
                        continue
                    size = max(float(span.get("size", 0)) for span in spans)
                    x0, y0 = float(line["bbox"][0]), float(line["bbox"][1])
                    rows.append((y0, x0, size, text))
    except Exception:
        return (), ()
    if not rows:
        return (), ()
    top = [row for row in rows if row[0] <= height * 0.3]
    top.sort(key=lambda row: (round(row[0] / 4), row[1]))
    header = tuple(dict.fromkeys(row[3] for row in top))
    body_size = sorted(row[2] for row in rows)[len(rows) // 2]
    big = sorted((row for row in rows if row[0] <= height * 0.45 and row[2] >= body_size * 1.4),
                 key=lambda row: (-row[2], row[0]))
    return header[:40], tuple(dict.fromkeys(row[3] for row in big))[:8]


def _docx_big_lines(path: Path) -> tuple[str, ...]:
    """Word paragraphs set in the Title style or in clearly larger type (the name)."""
    try:
        from docx import Document

        document = Document(str(path))
        paragraphs = list(document.paragraphs)
        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    paragraphs.extend(cell.paragraphs)
        for section in document.sections:
            paragraphs.extend(section.header.paragraphs)
        sized: list[tuple[float, str, bool]] = []
        for paragraph in paragraphs:
            text = _repair_letter_spacing(_clean_line(paragraph.text)).strip()
            if not text:
                continue
            sizes = [run.font.size.pt for run in paragraph.runs if run.font.size is not None]
            style = (paragraph.style.name if paragraph.style is not None else "") or ""
            sized.append((max(sizes) if sizes else 0.0, text, style.casefold() == "title"))
    except Exception:
        return ()
    if not sized:
        return ()
    known = sorted(size for size, _, _ in sized if size)
    body = known[len(known) // 2] if known else 0.0
    big = [(size, text) for size, text, title in sized if title or (body and size >= body * 1.4)]
    big.sort(key=lambda item: -item[0])
    return tuple(dict.fromkeys(text for _, text in big))[:8]


def _prepare(raw: str, links: list[str], *, header: tuple[str, ...] = (), big_lines: tuple[str, ...] = ()) -> _Text:
    lines = [_repair_letter_spacing(_clean_line(line)) for line in (raw or "").splitlines()]
    # Re-join words a PDF split with a hyphen at the end of a line.
    text = "\n".join(lines)
    text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text)
    lines = [line for line in text.splitlines()]
    sections = extract_sections("\n".join(line for line in lines if line.strip()))
    return _Text(text=text, lines=[line.strip() for line in lines], sections=sections, links=links,
                 header=tuple(header), big_lines=tuple(big_lines))


# ------------------------------------------------------------------ extraction
def _extract(doc: _Text, *, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    email = extract_email(doc)
    name = extract_name(doc, email)
    phone = extract_phone(doc)
    skills, skills_source = extract_skills(doc)
    roles = extract_roles(doc, name)
    years, years_source = extract_experience(doc, today)
    linkedin, naukri = extract_profile_links(doc)
    city = extract_city(doc, name)
    details: dict[str, Any] = {
        "name": name,
        "email": email,
        "phone": phone,
        "skills": skills,
        "skills_source": skills_source,
        "roles": roles,
        "experience_years": years,
        "experience_source": years_source,
        "linkedin": linkedin,
        "naukri": naukri,
        "city": city,
        "location": city,
    }
    labels = {"name": "Name", "email": "Email", "phone": "Phone", "skills": "Skills", "roles": "Target roles",
              "experience_years": "Experience"}
    details["found"] = [label for key, label in labels.items() if details[key] not in ("", None, [])]
    details["missing"] = [label for key, label in labels.items() if details[key] in ("", None, [])]
    return details


# ------------------------------------------------------------------ email
def extract_email(doc: _Text | str) -> str:
    text = doc.text if isinstance(doc, _Text) else str(doc or "")
    for match in _EMAIL_RE.finditer(text):
        value = match.group(1).strip(".")
        if re.search(r"\.(?:png|jpe?g|gif|svg|webp)$", value, re.I) or re.search(r"@(?:example|domain|email)\.com$", value, re.I):
            continue
        return value
    if isinstance(doc, _Text):
        for link in doc.links:
            if link.lower().startswith("mailto:"):
                value = link[7:].split("?", 1)[0].strip()
                if _EMAIL_RE.fullmatch(value):
                    return value
    return ""


# ------------------------------------------------------------------ phone
def extract_phone(doc: _Text | list[str]) -> str:
    lines = doc.lines if isinstance(doc, _Text) else [str(line).strip() for line in doc]
    pool = list(lines[:80])
    near_top = 15
    if isinstance(doc, _Text):
        contact = [line.strip() for line in (doc.sections.get("contact") or "").splitlines()]
        pool = [*doc.header, *contact, *pool]
        near_top = len(doc.header) + len(contact) + 15
    candidates: list[tuple[int, int, str]] = []
    for index, line in enumerate(pool):
        if not line:
            continue
        for match in _PHONE_RE.finditer(line):
            raw = match.group(1).strip(" .-")
            value = _tidy_phone(raw)
            if not _looks_like_phone(value, line, match.start()):
                continue
            prefix = line[:match.start()]
            labelled = bool(_PHONE_LABEL_RE.search(prefix[-30:])) or "☎" in prefix or "📞" in prefix
            rank = 0 if labelled else 1 if index < near_top else 2
            candidates.append((rank, index, value))
    if not candidates and isinstance(doc, _Text):
        for link in doc.links:
            if link.lower().startswith("tel:"):
                value = link[4:].strip()
                if 10 <= len(re.sub(r"\D", "", value)) <= 15:
                    return value
    if not candidates:
        return ""
    candidates.sort()
    return candidates[0][2]


def _tidy_phone(raw: str) -> str:
    value = re.sub(r"\s+", " ", raw).strip(" .-")
    # Keep a closing bracket only if it closes one we kept.
    while value.endswith(")") and value.count("(") < value.count(")"):
        value = value[:-1].rstrip()
    if value.startswith(")"):
        value = value[1:].lstrip()
    return value


def _looks_like_phone(value: str, line: str, start: int) -> bool:
    digits = re.sub(r"\D", "", value)
    if not 10 <= len(digits) <= 15:
        return False
    # Year ranges and dates: "2019 - 2023", "01/2020 - 03/2022".
    if re.fullmatch(r"(?:(?:19|20)\d{2}\s*[-–/.\s]\s*){1,3}(?:19|20)\d{2}", value):
        return False
    if re.search(r"\b(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}\b", value):
        return False
    if re.fullmatch(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}.*", value):
        return False
    before = line[max(0, start - 25):start].casefold()
    if re.search(r"\b(?:cgpa|gpa|pin|pincode|pin code|zip|aadhaar|aadhar|pan|roll|reg(?:istration)?|id|isbn|doi|enrol(?:l)?ment|admission|account|a/c|employee)\b(?:\s*(?:no|number|num|#))?\.?\W*$", before):
        return False
    # A long run with no separators and more than 13 digits is an ID, not a phone.
    if re.fullmatch(r"\d{14,}", digits) and not value.startswith("+"):
        return False
    return True


# ------------------------------------------------------------------ name
def extract_name(doc: _Text | list[str], email: str = "") -> str:
    lines = doc.lines if isinstance(doc, _Text) else [str(line).strip() for line in doc]
    for line in lines[:30]:
        match = _NAME_LABEL_RE.match(line)
        if match:
            candidate = _clean_name(match.group(1))
            if _plausible_name(candidate, require_capitals=False):
                return candidate
    heading_keys = {_heading_key(alias) for names in SECTION_ALIASES.values() for alias in names}
    email_key = re.sub(r"[^a-z]", "", email.split("@", 1)[0].casefold()) if email else ""
    if isinstance(doc, _Text):
        # The name is the largest type at the top of the page.
        for line in doc.big_lines:
            if _heading_key(line) in heading_keys:
                continue
            for part in re.split(r"\s*[|•·,–—]\s*|\s{2,}", line):
                candidate = _clean_name(part)
                if _plausible_name(candidate):
                    return candidate
        lines = [*lines, *[line.strip() for line in (doc.sections.get("contact") or "").splitlines()]]
    candidates: list[tuple[int, int, str]] = []
    seen = 0
    contact_start = len(doc.lines) if isinstance(doc, _Text) else len(lines)
    for index, line in enumerate(lines):
        if not line:
            continue
        seen += 1
        if seen > 14 and index < contact_start:
            continue
        if _heading_key(line) in heading_keys and seen > 1:
            # The first section heading ends the header, except on two-column
            # pages where the sidebar comes first; keep looking a little.
            if seen > 6 and index < contact_start:
                seen = 15
            continue
        for part in re.split(r"\s*[|•·,–—]\s*|\s{2,}|\s+-\s+", line):
            candidate = _clean_name(part)
            if _plausible_name(candidate):
                score = 0
                tokens = [re.sub(r"[^a-z]", "", word.casefold()) for word in candidate.split()]
                if email_key and any(len(token) >= 3 and token in email_key for token in tokens):
                    score -= 2
                candidates.append((score, index, candidate))
                break
    if not candidates and email_key:
        # Tables and sidebars can push the name far down the text layer; a
        # line whose words spell the email address is the name.
        for line in lines[:80]:
            for part in re.split(r"\s*[|•·,–—]\s*|\s{2,}", line):
                candidate = _clean_name(part)
                tokens = [re.sub(r"[^a-z]", "", word.casefold()) for word in candidate.split()]
                if _plausible_name(candidate) and sum(len(token) >= 3 and token in email_key for token in tokens) >= min(2, len(tokens)):
                    return candidate
    if not candidates:
        return ""
    candidates.sort()
    return candidates[0][2]


def _clean_name(value: str) -> str:
    value = _EMAIL_RE.sub(" ", value)
    value = re.sub(r"https?://\S+|www\.\S+", " ", value)
    value = re.sub(r"\s+", " ", value).strip(" .,:;-–|•")
    value = _HONORIFICS.sub("", value)
    return value


def _plausible_name(value: str, require_capitals: bool = True) -> bool:
    if not value or len(value) > 60:
        return False
    words = value.split()
    if not 2 <= len(words) <= 5:
        return False
    if any(not re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[.'’-])*\.?", word) for word in words):
        return False
    lowered = {word.casefold().strip(".") for word in words}
    if lowered & _NOT_NAME_WORDS:
        return False
    if value.casefold() in {skill.casefold() for skill in KNOWN_SKILLS}:
        return False
    from .locations import resolve

    place = resolve(value)
    if place.known and place.kind in {"city", "state", "country"}:
        return False
    letters = [word for word in words if len(word.strip(".")) > 1]
    if not letters:
        return False
    if not require_capitals:
        return True
    return all(word[0].isupper() for word in words)


# ------------------------------------------------------------------ skills
def extract_skills(doc: _Text) -> tuple[list[str], str]:
    """Skills as written in the resume's Skills section(s); ("text") when there is none."""
    blocks = [doc.sections.get(key, "") for key in ("skills", "core_competencies")]
    lines = [line for block in blocks for line in block.splitlines()]
    found: list[str] = []
    previous = ""
    for raw in lines:
        line = re.sub(r"^[\s•*▪●◦➢>\-–—]+", "", raw).strip()
        if not line or _heading_key(line) in {_heading_key(alias) for alias in SECTION_ALIASES["skills"]}:
            continue
        if _heading_key(line.rstrip(":")) in _END_OF_SKILLS:
            break
        line = _join_wrapped(previous, line, found)
        previous = line
        for item in _skill_items(line):
            if not any(item.casefold() == existing.casefold() for existing in found):
                found.append(item)
    if found:
        return found[:50], "section"
    return _skills_from_text(doc.text), "text" if found == [] else "section"


# Two-word subjects that resumes often wrap after the first word.
_WRAPPED_TERMS = {
    "operating systems", "computer networks", "computer networking", "data structures", "software engineering",
    "computer architecture", "compiler design", "cloud computing", "distributed systems", "system design",
    "object oriented", "machine learning", "deep learning", "data analysis", "data analytics", "data science",
    "data visualization", "data mining", "data engineering", "web development", "project management",
    "problem solving", "time management", "team management", "customer service", "digital marketing",
    "financial analysis", "financial modelling", "financial modeling", "power bi", "google analytics",
    "spring boot", "unit testing", "manual testing", "automation testing", "version control", "ms excel",
    "microsoft excel", "advanced excel", "natural language", "computer vision", "neural networks",
}


def _join_wrapped(previous: str, line: str, found: list[str]) -> str:
    """A list wrapped onto the next line: "... Azure Data" + "Factory, Snowflake"."""
    if not previous or re.search(r"[,;|•:]\s*$", previous) or not re.search(r"[,;|•]", previous):
        return line
    last = re.split(r"[,;|•]", previous)[-1].strip()
    first = re.split(r"[,;|•]", line, maxsplit=1)[0].strip()
    joined = f"{last} {first}".casefold()
    if last and first and (joined in {skill.casefold() for skill in KNOWN_SKILLS} or joined in _WRAPPED_TERMS):
        if found and found[-1].casefold() == last.casefold():
            found.pop()
        return f"{last} {line}"
    return line


def _split_outside_brackets(value: str, separators: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    current = ""
    for char in value:
        if char in "([{":
            depth += 1
        elif char in ")]}" and depth:
            depth -= 1
        if depth == 0 and char in separators:
            parts.append(current)
            current = ""
            continue
        current += char
    parts.append(current)
    return parts


def _skill_items(line: str) -> list[str]:
    # "Programming | Java, Python" (a table row) or "Programming: Java, Python": drop the label.
    cells = [cell.strip() for cell in _split_outside_brackets(line, "|") if cell.strip()]
    if len(cells) == 2 and "," not in cells[0] and len(cells[0].split()) <= 4 and ("," in cells[1] or _is_skill_label(cells[0])):
        line = cells[1]
    label = re.match(r"^([^:,()]{1,40}):\s*(.+)$", line)
    if label and (_is_skill_label(label.group(1)) or "," in label.group(2) or len(label.group(1).split()) <= 4):
        line = label.group(2)
    if re.fullmatch(r"[^,;|•]{1,40}:", line.strip()):
        return []  # a label on its own line
    items: list[str] = []
    for part in _split_outside_brackets(line, ",;|•·"):
        item = _PROFICIENCY_RE.sub("", part.strip()).strip(" .;:-–")
        item = re.sub(r"\s*\betc\.?$", "", item, flags=re.I).strip(" ,.")
        item = re.sub(r"^(?:and|&)\s+", "", item, flags=re.I)
        if not _is_skill_item(item):
            continue
        items.append(item)
    return items


def _is_skill_label(value: str) -> bool:
    return value.strip().casefold().rstrip(":") in _SKILL_LABEL_WORDS


# Headings the ATS parser does not know; they end a Skills block.
_END_OF_SKILLS = {_heading_key(value) for value in (
    "declaration", "personal details", "personal information", "personal profile", "personal data",
    "references", "reference", "hobbies", "strengths", "my strengths", "extra curricular", "extracurricular",
    "co curricular", "date", "place", "signature", "contact", "contact details", "family details",
    "passport details", "additional information", "work experience", "experience", "education", "projects",
)}

# Category words that are never a skill on their own.
_PURE_LABELS = {
    "languages", "language", "programming", "programming languages", "frameworks", "framework", "libraries",
    "library", "tools", "tool", "databases", "database", "platforms", "platform", "technologies", "technology",
    "others", "other", "skills", "technical skills", "core skills", "key skills", "soft skills", "ide", "ides",
    "packages", "concepts", "methodologies", "domain", "web technologies",
}


def _is_skill_item(item: str) -> bool:
    if not item or len(item) > 60 or not re.search(r"[A-Za-z]", item):
        return False
    if len(item.split()) > 6:
        return False
    if item.casefold() in _SPOKEN_LANGUAGES or item.casefold() in _PURE_LABELS:
        return False
    if _EMAIL_RE.search(item) or re.search(r"https?://|www\.", item, re.I):
        return False
    if re.search(r"\b(?:19|20)\d{2}\b", item) and not re.search(r"\b(?:office|server|excel|windows|visual studio)\s+(?:19|20)\d{2}\b", item, re.I):
        return False
    if re.search(r"[.!?]$", item) and len(item.split()) > 3:
        return False
    return True


def _skills_from_text(text: str) -> list[str]:
    """No Skills section: known skill names exactly as they appear in the text."""
    found: list[tuple[int, str]] = []
    for skill in KNOWN_SKILLS:
        if len(skill) < 2:
            continue
        match = re.search(rf"(?<![\w+#.-]){re.escape(skill)}(?![\w+#-])", text, re.I)
        if match:
            found.append((match.start(), match.group(0)))
    found.sort()
    result: list[str] = []
    for _, value in found:
        if not any(value.casefold() == item.casefold() for item in result):
            result.append(value)
    return result[:30]


# ------------------------------------------------------------------ roles
def extract_roles(doc: _Text, name: str = "", limit: int = 3) -> list[str]:
    """Job titles the resume itself states: headline, objective, then recent jobs."""
    roles: list[str] = []

    def add(title: str) -> None:
        tidy = _tidy_title(title)
        if tidy and not any(tidy.casefold() == item.casefold() for item in roles):
            roles.append(tidy)

    headline = _headline(doc, name)
    if headline:
        add(headline)
    for title in _objective_titles(doc):
        add(title)
    for title in _experience_titles(doc)[:2]:
        add(title)
    return roles[:limit]


_TITLE_ADJECTIVES = re.compile(
    r"^(?:(?:a|an|the|highly|very|compassionate|dedicated|motivated|self[- ]motivated|passionate|result[s]?[- ]driven|"
    r"result[s]?[- ]oriented|detail[- ]oriented|experienced|skilled|enthusiastic|hard[- ]?working|dynamic|creative|"
    r"ambitious|proactive|innovative|accomplished|seasoned|versatile|energetic|diligent|aspiring|budding|"
    r"competent|committed|confident|curious|driven|focused|organized|organised|professional|reliable|"
    r"resourceful|talented|qualified|certified|young|eager|enthusiastic|analytical|strategic|"
    r"customer[- ]focused|data[- ]driven|award[- ]winning)\s+)+",
    re.I,
)


def _tidy_title(value: str) -> str:
    text = re.sub(r"\s+", " ", value or "").strip(" ,.;:-–|")
    text = re.sub(r"\s*\([^)]*\)?\s*$", "", text).strip(" ,.;:-–|()")
    text = _TITLE_ADJECTIVES.sub("", text).strip()
    if not text or len(text) > 60 or len(text.split()) > 6 or not _ROLE_NOUN_RE.search(text):
        return ""
    if re.search(r"\d|@|https?://", text):
        return ""
    if _INTERN_RE.search(text):
        return ""
    from .role_catalog import canonical_title

    return canonical_title(text)


def _headline(doc: _Text, name: str) -> str:
    """The title under (or beside) the name: "Senior Data Analyst"."""
    lines = [line for line in doc.lines if line]
    for index, line in enumerate(lines[:10]):
        parts = [part.strip() for part in re.split(r"\s*[|•·]\s*|\s{2,}", line) if part.strip()]
        if name and name in parts:
            rest = [part for part in parts if part != name]
            for part in rest:
                if _tidy_title(part) and not _EMAIL_RE.search(part):
                    return part
            following = lines[index + 1] if index + 1 < len(lines) else ""
            first = re.split(r"\s*[|•·]\s*", following)[0].strip()
            if first and len(first.split()) <= 6 and _tidy_title(first) and not re.search(r"[.!?]$", first):
                return first
            return ""
    return ""


_OBJECTIVE_TITLE_RES = (
    re.compile(r"\b(?:seeking|looking for|aspiring|aspire to (?:be|become|work as)|applying for|interested in)\s+(?:an?\s+|the\s+)?(?:position|role|job|opportunity)?\s*(?:as|of|for)?\s*(?:an?\s+)?([A-Z][\w/&+.-]*(?:\s+[A-Z][\w/&+.-]*){0,4})", re.I),
    re.compile(r"\b(?:career|work|job|start(?:ing)? my career|position|role)\s+as\s+(?:an?\s+)?([A-Za-z][\w/&+.-]*(?:\s+[A-Za-z][\w/&+.-]*){0,4})", re.I),
    re.compile(r"^(?:an?\s+)?([A-Za-z][\w/&+.-]*(?:\s+[A-Za-z][\w/&+.-]*){0,4})\s+(?:with|having|looking|seeking|who|skilled|experienced|passionate)\b", re.I),
)


def _objective_titles(doc: _Text) -> list[str]:
    text = " ".join((doc.sections.get("summary") or "").split())[:400]
    if not text:
        return []
    found: list[str] = []
    for pattern in _OBJECTIVE_TITLE_RES:
        for match in pattern.finditer(text):
            phrase = match.group(1)
            # Cut the phrase at the role noun: "Software Engineer role where ..." -> "Software Engineer".
            words = phrase.split()
            for end in range(len(words), 0, -1):
                candidate = " ".join(words[:end])
                if _ROLE_NOUN_RE.search(words[end - 1]) and _tidy_title(candidate):
                    found.append(_title_case_like(_TITLE_ADJECTIVES.sub("", candidate).strip()))
                    break
    return found


def _title_case_like(value: str) -> str:
    """"data analyst" (sentence text) -> "Data Analyst"; keeps "DevOps", "AI"."""
    words = []
    for word in value.split():
        words.append(word if any(char.isupper() for char in word) else word[:1].upper() + word[1:])
    return " ".join(words)


def _experience_lines(doc: _Text) -> list[str]:
    """Experience lines, with a date range split over two lines put back together."""
    lines = [line.strip() for line in doc.sections.get("experience", "").splitlines() if line.strip()]
    joined: list[str] = []
    for line in lines:
        if joined and re.search(rf"{_DATE}\s*(?:-|–|—|to|till|until)\s*$", joined[-1], re.I) \
                and re.match(rf"\(?\s*(?:{_DATE}|{_PRESENT})\b", line, re.I):
            joined[-1] = f"{joined[-1]} {line}"
        elif joined and re.search(rf"[(\[]?\s*{_MONTH_NAME}\.?\s*$", joined[-1], re.I) and re.match(r"\(?(?:19|20)\d{2}\b", line):
            joined[-1] = f"{joined[-1]} {line}"
        else:
            joined.append(line)
    return joined


def _experience_titles(doc: _Text) -> list[str]:
    """Job titles in Experience, most recent first (entries with dates)."""
    lines = _experience_lines(doc)
    entries: list[tuple[tuple[int, int], str]] = []
    for index, line in enumerate(lines):
        match = _RANGE_RE.search(line)
        if not match:
            continue
        start = _parse_date(match.group(1), end=False)
        title = _title_from_entry(line[:match.start()], lines[max(0, index - 2):index])
        if title and start:
            entries.append((start, title))
    entries.sort(key=lambda item: item[0], reverse=True)
    return [title for _, title in entries]


def _title_from_entry(before_dates: str, previous: list[str]) -> str:
    text = re.sub(r"[(\[]\s*$", "", before_dates).strip(" |,–—-(")
    candidates: list[str] = []
    if text:
        candidates.extend(part.strip() for part in re.split(r"\s*[|,]\s*|\s+[-–—@]\s+|\s+at\s+", text) if part.strip())
    for line in reversed(previous):
        if line.startswith("•") or _RANGE_RE.search(line):
            break
        candidates.extend(part.strip() for part in re.split(r"\s*[|,]\s*|\s+[-–—@]\s+|\s+at\s+", line) if part.strip())
    for candidate in candidates:
        if _INTERN_RE.search(candidate):
            return ""
        tidy = _tidy_title(candidate)
        if tidy:
            return candidate.strip()
    return ""


# ------------------------------------------------------------------ experience
def extract_experience(doc: _Text, today: date) -> tuple[float | None, str]:
    """Years of experience: as stated in the summary, else from job dates.

    Internships are not counted. Returns (years, source) where source is
    "stated", "dates", "fresher" or "" when the resume does not show it.
    """
    stated = _stated_years(doc)
    if stated is not None:
        return stated, "stated"
    months, internships = _employment_months(doc, today)
    if months:
        return _round_half(months / 12), "dates"
    if internships or _FRESHER_RE.search(doc.text) or (not doc.sections.get("experience") and doc.sections.get("education")):
        return 0.0, "fresher"
    return None, ""


def _stated_years(doc: _Text) -> float | None:
    areas = [doc.sections.get("summary", ""), "\n".join(doc.lines[:25])]
    for area in areas:
        text = " ".join(area.split())
        for match in _STATED_YEARS_RE.finditer(text):
            context = text[max(0, match.start() - 30):match.end() + 10].casefold()
            if re.search(r"\b(?:degree|course|program|programme|warranty|old)\b", context):
                continue
            number = match.group(1).casefold()
            years = float(_WORD_NUMBERS.get(number, number))
            if match.group(2):
                years += int(match.group(2)) / 12
            if 0 < years <= 50:
                return _round_half(years)
        match = _STATED_MONTHS_RE.search(text)
        if match and "internship" not in match.group(0).casefold():
            months = int(match.group(1))
            if 0 < months < 60:
                return _round_half(months / 12)
    return None


def _round_half(value: float) -> float:
    return round(value * 2) / 2


def _parse_date(value: str, *, end: bool) -> tuple[int, int] | None:
    text = value.strip().casefold().replace("’", "'")
    match = re.match(rf"({_MONTH_NAME})\.?\s*'?\s*((?:19|20)?\d{{2}})$", text)
    if match:
        month = _MONTHS[match.group(1)[:3] if match.group(1)[:3] in _MONTHS else match.group(1)]
        year = int(match.group(2))
        year = year + 2000 if year < 100 else year
        return year, month
    match = re.match(r"(\d{1,2})\s*[/.-]\s*((?:19|20)\d{2})$", text)
    if match and 1 <= int(match.group(1)) <= 12:
        return int(match.group(2)), int(match.group(1))
    match = re.match(r"((?:19|20)\d{2})\s*[/.-]\s*(\d{1,2})$", text)
    if match and 1 <= int(match.group(2)) <= 12:
        return int(match.group(1)), int(match.group(2))
    match = re.match(r"((?:19|20)\d{2})$", text)
    if match:
        return int(match.group(1)), 12 if end else 1
    return None


def _employment_months(doc: _Text, today: date) -> tuple[int, bool]:
    """Total months in jobs (overlaps merged) and whether internships were seen."""
    lines = _experience_lines(doc)
    spans: list[tuple[int, int]] = []
    internships = False
    for index, line in enumerate(lines):
        if line.startswith("•"):
            continue
        for match in _RANGE_RE.finditer(line):
            start = _parse_date(match.group(1), end=False)
            end_text = match.group(2)
            end = (today.year, today.month) if re.fullmatch(_PRESENT, end_text.strip(), re.I) else _parse_date(end_text, end=True)
            if not start or not end:
                continue
            start_index = start[0] * 12 + start[1] - 1
            end_index = min(end[0] * 12 + end[1] - 1, today.year * 12 + today.month - 1)
            if end_index < start_index:
                continue
            context = " ".join([line[:match.start()], *lines[max(0, index - 2):index]])
            if _INTERN_RE.search(context) or _INTERN_RE.search(line[match.end():match.end() + 30]):
                internships = True
                continue
            spans.append((start_index, end_index))
    if not spans:
        return 0, internships
    spans.sort()
    total = 0
    current_start, current_end = spans[0]
    for start, end in spans[1:]:
        if start <= current_end + 1:
            current_end = max(current_end, end)
        else:
            total += current_end - current_start + 1
            current_start, current_end = start, end
    total += current_end - current_start + 1
    return total, internships


# ------------------------------------------------------------------ links
def extract_profile_links(doc: _Text) -> tuple[str, str]:
    """(LinkedIn URL, Naukri URL) written or linked in the resume, or ""."""
    candidates = [*doc.links, *(match.group(0) for match in _URL_RE.finditer(doc.text))]
    linkedin = naukri = ""
    for raw in candidates:
        url = _tidy_url(raw)
        host_path = re.sub(r"^https?://", "", url, flags=re.I)
        lowered = host_path.casefold()
        if not linkedin and re.match(r"(?:[a-z]{2,3}\.)?(?:www\.)?linkedin\.com/(?:in|pub)/[^/?#\s]+", lowered):
            linkedin = url
        elif not naukri and re.match(r"(?:www\.)?naukri\.com/.+", lowered) and not re.match(r"(?:www\.)?naukri\.com/?$", lowered):
            naukri = url
    return linkedin, naukri


def _tidy_url(raw: str) -> str:
    url = raw.strip().strip(".,;:)]}>\"'")
    if not re.match(r"https?://", url, re.I):
        url = "https://" + url
    return url


# ------------------------------------------------------------------ city
def extract_city(doc: _Text, name: str = "") -> str:
    """The city in the contact details, as a Locations value ("Kolkata"), or ""."""
    from .locations import cities_in, metro_head, resolve

    heading_keys = {_heading_key(alias) for names in SECTION_ALIASES.values() for alias in names}
    header: list[str] = []
    # PDF contact details can appear after the body in the text layer.
    for lines in (doc.header, doc.lines[:14]):
        for line in lines:
            if _heading_key(line) in heading_keys:
                break
            if line.strip():
                header.append(line)
    contact = [line for line in (doc.sections.get("contact") or "").splitlines() if line.strip()]
    # The top of the page as printed comes first: designed templates store the
    # contact row late, and PDF readers differ in how they split it into lines.
    pool = [line for line in dict.fromkeys([*doc.header, *header, *contact]) if not _RANGE_RE.search(line)]
    best: tuple[int, str] | None = None
    for line in pool:
        if name and line.strip() == name:
            continue
        parts = [part for part in re.split(r"\s*[|•·]\s*|\s{2,}", line) if part.strip()]
        for part in parts:
            if name and part.strip() == name:
                continue
            if _EMAIL_RE.search(part) or re.search(r"https?://|www\.|\.com/|linkedin\.|github\.", part, re.I):
                continue
            # Icon labels printed beside the values ("Email LinkedIn HOWRAH").
            part = re.sub(r"\b(?:e-?mail|phone|mobile|linkedin|github|portfolio|website)\b", " ", part, flags=re.I).strip()
            if not part:
                continue
            labelled = bool(re.match(r"^\s*(?:address|location|city|current location|based in|residence)\s*[:\-–]", part, re.I))
            found = cities_in(part)
            if not found:
                continue
            heads = [item for item in found if metro_head(item[0]) == item[0] and len(found) > 1]
            city, _ = heads[0] if heads else (found[-1] if labelled else found[0])
            place = resolve(city)
            rank = 0 if labelled else 1 if "," in part else 2
            if best is None or rank < best[0]:
                best = (rank, place.value)
    return best[1] if best else ""
