from __future__ import annotations

import html
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import quote_plus

import requests

from . import http_client
from .config import SearchConfig
from .models import CandidateProfile, JobLead, Resume
from .ats_semantic import semantic_similarities
from .job_families import candidate_families, competency_fit, family_related_titles, family_search_titles
from .resume import KNOWN_SKILLS, canonicalize_skill

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
    )
}
# (connect, read) seconds. A blocked portal usually fails at connect time, so a
# short connect timeout stops one slow host from stretching the whole run.
TIMEOUT_SECONDS = (4, 10)
DETAIL_TIMEOUT_SECONDS = (3, 6)
# After this many failed requests a portal is treated as blocking for the rest
# of the run, instead of every remaining role/city search waiting to time out.
PORTAL_FAILURE_LIMIT = 3
DETAIL_FAILURE_LIMIT = 4
INDIAN_CITIES = frozenset({
    "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi", "kolkata", "chennai", "gurgaon", "noida",
})
JOB_SKILLS = frozenset(KNOWN_SKILLS) | frozenset({
    "large language models", "llm", "rag", "graph rag", "vector database",
    "knowledge graph", "mcp", "aws bedrock", "vertex ai", "multi-agent systems",
    "langchain", "llamaindex", "genai", "data engineering", "etl",
    "statistics", "data analysis", "data modeling", "experimentation",
    "embeddings", "semantic search", "mlops", "agent orchestration",
})
GENERIC_JOB_SKILLS = frozenset({"ai", "ml", "artificial intelligence", "data analytics", "algorithms"})
REQUIRED_HEADING = r"\b(?:required|essential|must.have|minimum)\s+(?:skills|qualifications|requirements)\b\s*[:\-]?"
OPTIONAL_HEADING = r"\b(?:preferred|desirable|nice.to.have|benefits|about us)\s*(?:skills|qualifications|requirements)?\b\s*[:\-]?"


@dataclass(frozen=True)
class SearchIntent:
    roles: tuple[str, ...]
    skills: tuple[str, ...]
    locations: tuple[str, ...]
    experience_years: float = 0.0
    profile_summary: str = ""
    job_description: str = ""
    # Search queries: the target roles, then early-career and alternative
    # titles for the same jobs ("Junior Data Analyst", "MIS Analyst").
    search_roles: tuple[str, ...] = ()
    # Alternative titles for the same jobs; a posting with one of these titles
    # counts as a role match, ranked a little below an exact target title.
    related_roles: tuple[str, ...] = ()

    @property
    def query_roles(self) -> tuple[str, ...]:
        return self.search_roles or self.roles

    @property
    def query(self) -> str:
        terms = list(self.roles[:2]) + list(self.skills[:4])
        return " ".join(dict.fromkeys(term for term in terms if term))


class PortalAdapter:
    name = "base"
    deadline = math.inf

    def _reset_run_state(self) -> None:
        self._failures = 0
        self._detail_failures = 0
        self._structured_blocked = False
        self._lock = threading.Lock()

    def _record_failure(self, kind: str = "_failures") -> None:
        with self._lock:
            setattr(self, kind, getattr(self, kind, 0) + 1)

    def _should_stop(self) -> bool:
        return time.monotonic() > self.deadline - 2 or getattr(self, "_failures", 0) >= PORTAL_FAILURE_LIMIT

    def search(
        self, intent: SearchIntent, config: SearchConfig, profile: CandidateProfile
    ) -> list[JobLead]:
        raise NotImplementedError


class LinkedInAdapter(PortalAdapter):
    name = "linkedin"

    def search(
        self, intent: SearchIntent, config: SearchConfig, profile: CandidateProfile
    ) -> list[JobLead]:
        self._reset_run_state()
        return _search_public_portal(self, intent, config, "India")

    def _fetch_public_jobs(
        self, query: str, location: str, config: SearchConfig, experience_years: float = 0.0, role: str = ""
    ) -> list[JobLead]:
        search_location, remote_filter = _linkedin_location(location)
        url = (
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
            f"?keywords={quote_plus(query)}&location={quote_plus(search_location)}"
            f"&f_TPR=r{max(1, config.freshness_days) * 86400}&f_E={quote_plus(_linkedin_experience_filter(experience_years))}{remote_filter}&start=0"
        )
        try:
            response = http_client.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.RequestException:
            self._record_failure()
            return []

        cards = response.text.split("base-card")
        leads: list[JobLead] = []
        for card in cards:
            title = _first_match(card, r'class="[^"]*base-search-card__title[^"]*"[^>]*>\s*(.*?)\s*</')
            company = _first_match(card, r'class="[^"]*base-search-card__subtitle[^"]*"[^>]*>.*?<a[^>]*>\s*(.*?)\s*</a>')
            job_location = _first_match(card, r'class="[^"]*job-search-card__location[^"]*"[^>]*>\s*(.*?)\s*</')
            job_url = _first_match(card, r'href="(https://[^"]*linkedin\.com/jobs/view/[^"?]+)')
            posted_at = _first_match(card, r'<time[^>]*datetime="([^"]+)"')
            if title and job_url:
                leads.append(
                    JobLead(
                        portal=self.name,
                        title=_clean_html(title),
                        company=_clean_html(company),
                        location=_clean_html(job_location) or search_location,
                        url=job_url,
                        description=f"LinkedIn public listing matched {role or query} ({_experience_label(experience_years)})",
                        posted_at=posted_at,
                        workplace_mode="remote" if remote_filter or "remote" in (job_location or location).casefold() else "unknown",
                        source_metadata={"source_type": "public_html", "freshness_requested_days": config.freshness_days,
                                         **_level_filter_metadata(experience_years, "linkedin")},
                    )
                )
            if len(leads) >= max(CARDS_PER_SEARCH, config.max_jobs_per_portal):
                break
        return leads


class NaukriAdapter(PortalAdapter):
    name = "naukri"

    def search(
        self, intent: SearchIntent, config: SearchConfig, profile: CandidateProfile
    ) -> list[JobLead]:
        self._reset_run_state()
        from dataclasses import replace as _replace

        from .locations import resolve

        # Naukri lists jobs in India only; places abroad are searched elsewhere.
        indian = tuple(item for item in intent.locations if resolve(item).kind == "remote" or resolve(item).in_india)
        if intent.locations and not indian:
            return []
        return _search_public_portal(self, _replace(intent, locations=indian), config, "India")

    def _fetch_public_jobs(
        self, query: str, location: str, config: SearchConfig, experience_years: float = 0.0, role: str = ""
    ) -> list[JobLead]:
        structured = [] if getattr(self, "_structured_blocked", False) else self._fetch_structured_jobs(query, location, config, experience_years)
        if structured:
            return structured
        if self._should_stop():
            return []
        url = _naukri_search_url(query, location, config, experience_years)
        try:
            response = http_client.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.RequestException:
            self._record_failure()
            return []

        leads: list[JobLead] = []
        if '"jdURL"' not in response.text:
            # Naukri now renders results in the browser; the page it serves to a
            # program carries no listings. Say so instead of "no postings".
            self.last_error = "blocked:listings load only in a browser"
            return []
        for match in re.finditer(r'"title":"(?P<title>.*?)".{0,600}?"jdURL":"(?P<url>.*?)"', response.text):
            fragment = match.group(0)
            title = _clean_json_text(match.group("title"))
            job_url = _clean_json_text(match.group("url"))
            company = _clean_json_text(_first_match(fragment, r'"(?:companyName|company)":"(.*?)"'))
            job_location = _clean_json_text(_first_match(fragment, r'"(?:location|placeholders)":"(.*?)"'))
            posted_at = _clean_json_text(_first_match(fragment, r'"(?:createdDate|postedDate|footerPlaceholderLabel)":"(.*?)"'))
            if job_url.startswith("/"):
                job_url = f"https://www.naukri.com{job_url}"
            if title and job_url:
                leads.append(
                    JobLead(
                        portal=self.name,
                        title=title,
                        company=company,
                        location=job_location or location,
                        url=job_url,
                        description=f"Naukri public listing matched {role or query} ({_experience_label(experience_years)})",
                        posted_at=posted_at,
                        workplace_mode="remote" if "remote" in (job_location or location).casefold() else "unknown",
                        source_metadata={"source_type": "public_html", "freshness_requested_days": config.freshness_days,
                                         **_level_filter_metadata(experience_years, "naukri")},
                    )
                )
            if len(leads) >= config.max_jobs_per_portal:
                break
        return leads


    def _fetch_structured_jobs(
        self, query: str, location: str, config: SearchConfig, experience_years: float
    ) -> list[JobLead]:
        """Read Naukri's JSON search response when it is served to public clients.

        Naukri can answer with a CAPTCHA/406 instead; that is respected and the
        caller falls back to the public page. No anti-bot token is generated.
        """
        remote = location.strip().casefold() in {"remote", "work from home", "wfh"}
        params = {
            "noOfResults": 20, "urlType": "search_by_key_loc", "searchType": "adv", "keyword": query,
            "experience": _whole_years(experience_years), "jobAge": max(1, config.freshness_days), "pageNo": 1,
        }
        if remote:
            params["wfhType"] = 2
        else:
            params["location"] = _naukri_place(location)
        url = "https://www.naukri.com/jobapi/v3/search?" + "&".join(f"{key}={quote_plus(str(value))}" for key, value in params.items())
        headers = {**HEADERS, "Accept": "application/json", "appid": "109", "systemid": "Naukri"}
        try:
            response = http_client.get(url, headers=headers, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError, TypeError):
            # Naukri usually answers 406/CAPTCHA here; don't try it again this run.
            self._structured_blocked = True
            return []
        records = payload.get("jobDetails") if isinstance(payload, dict) else None
        if not isinstance(records, list):
            self._structured_blocked = True
            return []
        leads = [lead for lead in (_naukri_lead(record, location, config, experience_years) for record in records if isinstance(record, dict)) if lead]
        return leads[: max(config.max_jobs_per_portal, 1) * 2]


def _naukri_lead(record: dict, searched_location: str, config: SearchConfig, experience_years: float | None = None) -> JobLead | None:
    title = _clean_html(str(record.get("title") or ""))
    job_url = str(record.get("jdURL") or record.get("staticUrl") or "").strip()
    if job_url.startswith("/"):
        job_url = f"https://www.naukri.com{job_url}"
    if not title or not job_url.startswith("https://"):
        return None
    labels = {
        str(item.get("type") or "").casefold(): _clean_html(str(item.get("label") or ""))
        for item in record.get("placeholders") or [] if isinstance(item, dict)
    }
    location_label = labels.get("location", "")
    work_mode, _, cities = location_label.rpartition(" - ")
    skills = [part.strip() for part in str(record.get("tagsAndSkills") or "").split(",") if part.strip()]
    experience = labels.get("experience") or str(record.get("experienceText") or "")
    summary = _clean_html(str(record.get("jobDescription") or ""))
    description_parts = [summary]
    if skills:
        description_parts.append("Required Skills: " + ", ".join(skills) + ".")
    if experience:
        description_parts.append(f"Experience: {experience}.")
    salary = labels.get("salary", "")
    remote = bool(re.search(r"\bremote\b|work from home", location_label, re.I))
    return JobLead(
        portal="naukri",
        title=title,
        company=_clean_html(str(record.get("companyName") or "")),
        location=(cities or location_label or searched_location).strip(),
        url=job_url,
        description=" ".join(part for part in description_parts if part)[:12000],
        source_id=str(record.get("jobId") or ""),
        posted_at=str(record.get("createdDate") or ""),
        salary_text="" if re.search(r"not disclosed", salary, re.I) else salary,
        workplace_mode="remote" if remote else ("hybrid" if "hybrid" in work_mode.casefold() else "unknown"),
        source_metadata={
            "source_type": "naukri_public_json",
            "freshness_requested_days": config.freshness_days,
            "naukri_skills": skills[:25],
            "experience_label": experience,
            **(_level_filter_metadata(experience_years, "naukri") if experience_years is not None else {}),
        },
    )


def _search_pairs(roles: tuple[str, ...], locations: tuple[str, ...], budget: int) -> list[tuple[str, str]]:
    """Cover each requested role and city before repeating a search combination."""
    if not roles:
        return []
    count = min(max(len(roles), len(locations), 1), max(1, budget))
    pairs: list[tuple[str, str]] = []
    for offset in range(len(locations)):
        for index in range(count):
            pair = (roles[index % len(roles)], locations[(index + offset) % len(locations)])
            if pair not in pairs:
                pairs.append(pair)
            if len(pairs) >= budget:
                return pairs
    return pairs


# LinkedIn and Naukri are queried without an API key; keep their request count modest.
PUBLIC_PORTAL_TITLES = 6
# Listings read from one LinkedIn search page (the page holds up to 25).
CARDS_PER_SEARCH = 25


def _search_public_portal(
    adapter: LinkedInAdapter | NaukriAdapter, intent: SearchIntent, config: SearchConfig, fallback_location: str
) -> list[JobLead]:
    pairs = _search_pairs(intent.query_roles[:PUBLIC_PORTAL_TITLES], intent.locations or (fallback_location,), max(8, config.max_jobs_per_portal * 2))
    if not pairs:
        return []
    def fetch(pair: tuple[str, str]) -> list[JobLead]:
        if adapter._should_stop():
            return []
        role, location = pair
        return adapter._fetch_public_jobs(_role_skill_query(role, intent.skills), location, config, intent.experience_years, role)
    # Probe with one search first: if the portal is unreachable or blocking,
    # stop here instead of waiting for every role/city search to time out.
    first = fetch(pairs[0])
    if not first and getattr(adapter, "_failures", 0):
        return []
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(pairs) - 1))) as executor:
        batches = [first, *executor.map(fetch, pairs[1:])]
    # Interleave search results so one popular role or city cannot consume
    # the detail-fetch budget before other requested preferences are seen.
    leads: list[JobLead] = []
    seen: set[str] = set()
    for position in range(max((len(batch) for batch in batches), default=0)):
        for batch in batches:
            if position < len(batch) and batch[position].url not in seen:
                leads.append(batch[position])
                seen.add(batch[position].url)
    return _enrich_job_details(leads[: max(24, config.max_jobs_per_portal * 4)], adapter.name, adapter)


def build_search_intent(resume: Resume, profile: CandidateProfile) -> SearchIntent:
    roles = _ordered_unique(profile.target_roles or resume.inferred_roles) or ("Software Engineer",)
    skills = _ordered_unique(tuple(canonicalize_skill(skill) for skill in (*profile.skills, *resume.inferred_skills)))
    locations = profile.locations or ("Remote",)
    summary = resume.sections.get("summary", "") if resume.sections else ""
    from .role_catalog import related_titles, search_titles

    years = max(0.0, profile.experience_years)
    return SearchIntent(
        tuple(roles),
        tuple(skills),
        tuple(locations),
        years,
        summary,
        profile.job_description.strip(),
        search_roles=_with_family_titles(search_titles(tuple(roles), years), tuple(roles), years),
        related_roles=_with_area_roles(tuple(dict.fromkeys((*related_titles(tuple(roles)), *family_related_titles(tuple(roles), years)))),
                                       profile.job_area, roles),
    )


def _with_family_titles(searches: tuple[str, ...], roles: tuple[str, ...], years: float) -> tuple[str, ...]:
    """Add the equivalent titles of the role's job family at the candidate's level
    ("Principal Product Manager" with 12 years: Group PM, Head of Product, Senior PM...)."""
    from .role_catalog import MAX_SEARCH_TITLES

    keys = {title.casefold() for title in searches}
    extra = [title for title in family_search_titles(roles, years) if title.casefold() not in keys]
    return tuple([*searches, *extra][: max(MAX_SEARCH_TITLES, len(roles))])


def _with_area_roles(related: tuple[str, ...], area: str, roles) -> tuple[str, ...]:
    """Roles of the chosen job area count as related titles (shown, scored below exact matches)."""
    from .job_areas import area_roles

    extra = [title for title in area_roles(area)[:6] if title.casefold() not in {role.casefold() for role in roles}]
    return tuple(dict.fromkeys((*related, *extra)))


def rank_job_leads(
    jobs: list[JobLead], intent: SearchIntent, resume: Resume, config: SearchConfig | None = None,
    rejections: dict[str, dict[str, int]] | None = None,
) -> list[JobLead]:
    """Score and rank leads using every configured candidate signal."""
    summary = intent.profile_summary or (resume.sections.get("summary", "") if resume.sections else "")
    candidate_text = " ".join((*intent.roles, *intent.skills, summary, intent.job_description))
    candidates: list[tuple[JobLead, float, float, float, float, float | None, float]] = []
    families = candidate_families(intent.roles)
    for job in jobs:
        # A blocked detail page leaves only our own placeholder text; nothing
        # in it is evidence about the posting's skills or experience.
        description = "" if _is_placeholder_description(job.description) else job.description
        job_text = f"{job.title} {description}"
        role_fit = intent_role_fit(intent, job.title, description)
        skill_fit = _skill_fit(intent.skills, description)
        coverage, missing = _requirement_coverage(intent.skills, description)
        if coverage is not None and len(job_requirement_skills(description)) >= 3:
            skill_fit = min(skill_fit, coverage)
        if families:
            # Product, marketing, finance, HR, consulting... postings describe the work
            # ("roadmap", "stakeholders", "forecasting") more than they name tools.
            skill_fit = max(skill_fit, round(0.8 * competency_fit(families, job_text), 3))
        location_fit = _location_fit(intent.locations, job.location, job.workplace_mode)
        required, upper, evidence = experience_requirement(job.title, description, job.source_metadata)
        experience_fit = _experience_fit(required, intent.experience_years, job.title, upper)
        seniority_fit = _seniority_alignment(job.title, intent.experience_years)
        prepared = replace(job, required_experience=required, source_metadata={
            **job.source_metadata,
            "missing_required_skills": tuple(canonicalize_skill(skill) for skill in missing),
            "matched_skills": matched_candidate_skills(intent.skills, description)[:8],
            "experience_evidence": evidence,
            "experience_max_years": upper,
        })
        reason = ineligible_reason(prepared, intent, config)
        if reason is None:
            candidates.append((prepared, role_fit, skill_fit, location_fit, experience_fit, required, seniority_fit))
        elif rejections is not None:
            source = rejections.setdefault(str(job.source_metadata.get("found_by") or job.portal), {})
            source[reason] = source.get(reason, 0) + 1

    relevances = semantic_similarities(candidate_text, [f"{job.title} {job.description}" for job, *_ in candidates])
    scored: list[JobLead] = []
    for (job, role_fit, skill_fit, location_fit, experience_fit, required, seniority_fit), relevance in zip(candidates, relevances):
        # Location and experience are already eligibility gates, so the score
        # mostly separates leads by how well role and skills fit.
        score = round(100 * (0.30 * role_fit + 0.30 * skill_fit + 0.18 * experience_fit + 0.12 * location_fit + 0.10 * relevance) * seniority_fit)
        if required is None:
            score = min(score, 75)
            if intent.experience_years <= EARLY_CAREER_YEARS and not job.source_metadata.get("experience_filtered"):
                score = min(score, UNVERIFIED_EARLY_CAREER_CAP)
        if job.source_metadata.get("detail_unavailable"):
            score = min(score, 60)
        reasons = _match_reasons(role_fit, skill_fit, location_fit, experience_fit, required, intent, job, upper)
        scored.append(replace(job, match_score=max(0, min(100, score)), match_reasons=reasons, required_experience=required))
    return sorted(scored, key=lambda job: job.match_score, reverse=True)


def _term_coverage(terms: tuple[str, ...], text: str) -> float:
    if not terms:
        return 0.5
    normalized = text.casefold()
    matches = sum(1 for term in terms if term.casefold() in normalized)
    return min(1.0, matches / max(1, min(len(terms), 4)))


# Role families: titles that name a technology or a sibling role instead of the
# candidate's target role ("React JS Developer" for a Frontend Developer).
# Each entry: (target-role pattern, generic sibling title words, technology
# title words). A technology word only counts when it is one of the
# candidate's own skills, so a Java backend candidate is not matched to
# "Python Developer".
_ROLE_FAMILIES: tuple[tuple[re.Pattern[str], tuple[str, ...], tuple[str, ...]], ...] = (
    (re.compile(r"front[\s-]?end|ui developer|web developer|react developer", re.I),
     ("frontend", "front end", "front-end", "ui", "web ui"), ("react", "react.js", "angular", "vue", "vue.js", "javascript", "typescript", "next.js")),
    (re.compile(r"back[\s-]?end|java developer|api developer", re.I),
     ("backend", "back end", "back-end", "api", "server side"), ("java", "spring", "spring boot", "node.js", "node", "python", "golang", "go", ".net", "php", "django")),
    (re.compile(r"data analyst|business analyst|bi analyst|analytics", re.I),
     ("business intelligence", "bi", "mis", "reporting", "data analyst", "analytics"), ("power bi", "tableau", "sql", "excel", "looker")),
    (re.compile(r"devops|site reliability|\bsre\b|platform engineer|cloud engineer", re.I),
     ("site reliability", "sre", "platform", "infrastructure", "devops", "devsecops", "build and release", "cloud"), ("kubernetes", "aws", "azure", "gcp", "terraform")),
    (re.compile(r"machine learning|\bml\b|ai engineer|ai developer|data scientist|deep learning", re.I),
     ("machine learning", "ml", "ai", "deep learning", "nlp", "computer vision", "llm", "genai", "data scientist", "applied scientist"), ("pytorch", "tensorflow")),
    (re.compile(r"data engineer|etl developer|big data", re.I),
     ("big data", "etl", "data platform", "data pipeline", "analytics engineer"), ("spark", "hadoop", "kafka", "databricks", "snowflake", "airflow")),
)
_ROLE_NOUNS = re.compile(r"\b(?:developer|engineer|analyst|scientist|programmer|specialist|consultant|architect|sre|intern|trainee|apprentice)\b", re.I)
ROLE_FAMILY_FIT = 0.62


def _role_family_fit(roles: tuple[str, ...], title: str, skills: tuple[str, ...]) -> float:
    if not _ROLE_NOUNS.search(title):
        return 0.0
    lowered = title.casefold()
    own_skills = {skill.casefold() for skill in skills}
    for role in roles:
        for pattern, generic_words, tech_words in _ROLE_FAMILIES:
            if not pattern.search(role):
                continue
            if any(re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", lowered) for word in generic_words):
                return ROLE_FAMILY_FIT
            if any(word in own_skills and re.search(rf"(?<![\w]){re.escape(word)}(?:\s*\.?\s*js)?(?![\w])", lowered) for word in tech_words):
                return ROLE_FAMILY_FIT
    return 0.0


def _role_fit(roles: tuple[str, ...], title: str, description: str, skills: tuple[str, ...] = ()) -> float:
    if not roles:
        return 0.5
    title_tokens = _role_tokens(title)
    description_text = description.casefold()
    best = 0.0
    for role in roles:
        role_tokens = _role_tokens(role)
        if not role_tokens:
            continue
        exact_title = 1.0 if role.casefold() in title.casefold() else 0.0
        if role_tokens <= _GENERIC_ROLE_TOKENS and not exact_title:
            # "Developer" alone would otherwise match "Civil Engineer".
            continue
        title_overlap = len(role_tokens & title_tokens) / len(role_tokens)
        if title_overlap < 0.6 and not exact_title:
            continue
        description_overlap = min(0.6, sum(token in description_text for token in role_tokens) / max(1, len(role_tokens)))
        best = max(best, max(exact_title, 0.78 * title_overlap + 0.22 * description_overlap))
    if best < ROLE_FAMILY_FIT:
        best = max(best, _role_family_fit(roles, title, skills))
    return min(1.0, best)


@lru_cache(maxsize=1024)
def _named_candidate_skills(skills: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(
        canonicalize_skill(skill) for skill in skills
        if canonicalize_skill(skill).casefold() not in {"ai", "ml", "artificial intelligence"}
    ))


def matched_candidate_skills(skills: tuple[str, ...], text: str) -> tuple[str, ...]:
    """Candidate skills that the posting actually mentions (alias-aware)."""
    return tuple(skill for skill in _named_candidate_skills(skills) if _named_skill_in_text(skill, text))


def _skill_fit(skills: tuple[str, ...], text: str) -> float:
    named_skills = _named_candidate_skills(skills)
    if not named_skills:
        return 0.0
    matches = len(matched_candidate_skills(skills, text))
    # Five matched skills is a strong overlap; one or two is a weak one.
    return min(1.0, matches / max(1, min(len(named_skills), 5)))


@lru_cache(maxsize=2048)
def job_requirement_skills(description: str) -> tuple[str, ...]:
    """Extract named skills from the required portion of a detailed posting."""
    match = re.search(REQUIRED_HEADING, description, re.I)
    required_text = description[match.end():] if match else description
    if match:
        boundary = re.search(OPTIONAL_HEADING, required_text, re.I)
        if boundary:
            required_text = required_text[:boundary.start()]
    found = [skill for skill in sorted(JOB_SKILLS, key=len, reverse=True)
             if skill not in GENERIC_JOB_SKILLS and _named_skill_in_text(skill, required_text)]
    # Short aliases should not double count the corresponding long phrase.
    aliases = {"llm": "large language models", "rag": "graph rag", "nlp": "natural language processing",
               "genai": "generative ai", "aws": "aws bedrock"}
    return tuple(skill for skill in found if aliases.get(skill) not in found)


def _named_skill_in_text(skill: str, text: str) -> bool:
    return bool(_skill_pattern(skill.casefold().strip()).search(text))


@lru_cache(maxsize=4096)
def _skill_pattern(key: str) -> re.Pattern[str]:
    """Compile each skill's match pattern once (it was rebuilt per job)."""
    if key in {"c", "r", "go"}:
        label = {"c": "C", "r": "R", "go": r"(?:Go|Golang|[Gg]olang)"}[key]
        return re.compile(rf"(?<![\w+#/.-]){label}(?![\w+#/-])")
    return re.compile(rf"(?<![\w]){_skill_expression(key)}(?![\w+#])", re.I)


def _skill_expression(key: str) -> str:
    skill = key
    # Short skills (C, R, Go) are matched case-sensitively in _skill_pattern so
    # the letter "c" or the verb "go" in a posting is not read as a skill.
    aliases = {
        "postgresql": r"(?:postgresql|postgres)",
        "a/b testing": r"(?:a\s*/\s*b\s+test(?:ing|s)?)",
        "nlp": r"(?:nlp|natural language processing)",
        "eda": r"(?:eda|exploratory data analysis)",
        "etl": r"(?:etl|elt|extract,? transform,? (?:and )?load)",
        "javascript": r"(?:javascript|js)",
        "typescript": r"(?:typescript|ts)",
        "node.js": r"(?:node\.?js|nodejs)",
        "react": r"(?:react(?:\.?js)?)",
        "react.js": r"(?:react(?:\.?js)?)",
        "scikit-learn": r"(?:scikit[\s-]?learn|sklearn)",
        "kubernetes": r"(?:kubernetes|k8s)",
        "aws": r"(?:aws|amazon web services)",
        "gcp": r"(?:gcp|google cloud(?: platform)?)",
        "power bi": r"(?:power\s?bi)",
        "ci/cd": r"(?:ci\s*/\s*cd|cicd|continuous integration)",
        "hugging face": r"(?:hugging\s?face)",
        "machine learning": r"(?:machine learning)",
        "llm": r"(?:llms?|large language models?)",
        "golang": r"(?:golang|go lang)",
        "c++": r"(?:c\+\+|cpp)",
        "c#": r"(?:c#|c sharp|\.net)",
        "rest api": r"(?:rest(?:ful)?\s*apis?)",
        "computer vision": r"(?:computer vision)",
        "yolo": r"(?:yolo(?:v\d+)?)",
        "tensorflow": r"(?:tensorflow)",
        "pytorch": r"(?:pytorch|torch)",
        "mongodb": r"(?:mongo\s?db|mongo)",
        "excel": r"(?:ms excel|microsoft excel|excel)",
        "generative ai": r"(?:generative ai|genai)",
        "large language models": r"(?:large language models?|llms?)",
        "vector database": r"(?:vector (?:database|db)s?)",
        "knowledge graph": r"(?:knowledge graphs?)",
        "multi-agent systems": r"(?:multi.agent systems?|ai agents?)",
        "natural language processing": r"(?:natural language processing|nlp)",
        "rag": r"(?:rag|retrieval.augmented generation)",
        "data analysis": r"(?:data analys(?:is|tics)|exploratory data analysis|eda)",
        "data modeling": r"(?:data model(?:ing|ling))",
    }
    return aliases.get(skill, re.escape(skill))


def _requirement_coverage(skills: tuple[str, ...], description: str) -> tuple[float | None, tuple[str, ...]]:
    requirements = job_requirement_skills(description)
    if not requirements:
        return None, ()
    evidence = " ".join(skills)
    matched = tuple(skill for skill in requirements if _named_skill_in_text(skill, evidence))
    missing = tuple(skill for skill in requirements if skill not in matched)
    return len(matched) / len(requirements), missing


def _advanced_expertise_required(description: str) -> bool:
    match = re.search(REQUIRED_HEADING, description, re.I)
    scope = description[match.end():] if match else description
    if match:
        scope = re.split(OPTIONAL_HEADING, scope, maxsplit=1, flags=re.I)[0]
    return bool(re.search(
        r"\b(?:expert(?:ise)?\s+(?:in|with)|expert\s+[A-Za-z+#]+\s+(?:programming|engineering|development)|extensive hands.on|production.grade|proven track record)\b",
        scope, re.I,
    ))


CITY_ALIASES = {
    "bengaluru": ("bengaluru", "bangalore"),
    "gurugram": ("gurugram", "gurgaon"),
    "delhi": ("delhi", "new delhi", "delhi ncr"),
    "mumbai": ("mumbai", "bombay", "navi mumbai"),
    "kolkata": ("kolkata", "calcutta"),
    "chennai": ("chennai", "madras"),
    "hyderabad": ("hyderabad", "secunderabad"),
    "noida": ("noida", "greater noida"),
    "kochi": ("kochi", "cochin"),
    "thiruvananthapuram": ("thiruvananthapuram", "trivandrum"),
    "mysuru": ("mysuru", "mysore"),
    "vadodara": ("vadodara", "baroda"),
    "pune": ("pune",), "ahmedabad": ("ahmedabad",), "jaipur": ("jaipur",), "chandigarh": ("chandigarh",),
    "indore": ("indore",), "coimbatore": ("coimbatore",), "bhubaneswar": ("bhubaneswar",), "lucknow": ("lucknow",),
    "nagpur": ("nagpur",), "visakhapatnam": ("visakhapatnam", "vizag"), "thane": ("thane",),
}
NCR_CITIES = {"delhi", "gurugram", "noida", "faridabad", "ghaziabad"}
_FOREIGN_REGIONS = re.compile(
    r"\b(?:united states|usa|u\.s\.|us only|canada|united kingdom|uk|europe|emea|eu|germany|france|spain|"
    r"netherlands|poland|australia|new zealand|singapore|uae|dubai|latam|latin america|brazil|mexico|"
    r"philippines|japan|americas|north america)\b",
    flags=re.I,
)
_REMOTE_RE = re.compile(r"\b(?:remote|worldwide|anywhere|work from home|wfh|global)\b", flags=re.I)


def _canonical_city(value: str) -> str:
    lowered = re.sub(r"\s+", " ", value.casefold()).strip()
    for city, names in CITY_ALIASES.items():
        if any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lowered) for name in names):
            return city
    return lowered


def _job_cities(job_location: str) -> set[str]:
    lowered = job_location.casefold()
    found = {
        city for city, names in CITY_ALIASES.items()
        if any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lowered) for name in names)
    }
    found.update(city for city in INDIAN_CITIES if re.search(rf"(?<!\w){re.escape(city)}(?!\w)", lowered))
    return {_canonical_city(city) for city in found}


def _location_fit(locations: tuple[str, ...], job_location: str, workplace_mode: str = "unknown") -> float:
    """Score how well a posting's location satisfies the candidate's preferences.

    A different city is not a match just because both are in India: a Kolkata
    candidate should not be shown onsite roles in Chennai. Localities count as
    their city (Salt Lake City is Kolkata, Gurugram is Delhi NCR). "Anywhere in
    India", a state or a country covers every city in it. Remote postings count
    only when they are open to the countries the user chose (India by default).
    """
    if not locations:
        return 0.5
    from .locations import is_foreign_only, place_fit, resolve

    places = [resolve(location) for location in locations]
    job_remote = workplace_mode == "remote" or bool(_REMOTE_RE.search(job_location or ""))
    countries = {place.country for place in places if place.country} or {"IN"}
    explicit_remote = any(place.kind == "remote" for place in places)
    best = 0.0
    for place in places:
        if place.kind == "remote":
            continue
        best = max(best, place_fit(place, job_location, job_remote))
        if best >= 1.0:
            return 1.0
    if not best and not job_remote:
        # A country-wide posting with no city named ("India", "Pan India").
        normalized_job = re.sub(r"\s+", " ", (job_location or "").casefold()).strip()
        if "IN" in countries and re.search(r"^(?:pan )?india$|multiple locations|^various", normalized_job):
            best = 0.75
    if job_remote and not is_foreign_only(job_location or "", countries):
        best = max(best, 1.0 if explicit_remote else 0.85)
    return best


def _experience_fit(required: float | None, candidate_years: float, title: str, upper: float | None = None) -> float:
    if required is None:
        inferred = _seniority_experience(title)
        if inferred is None:
            return 0.55
        required = inferred
    if candidate_years + _experience_tolerance(candidate_years) < required:
        return max(0.0, 1 - (required - candidate_years) / 5)
    # Over-qualified: the posting's range tops out well below the candidate.
    if upper is not None and candidate_years >= upper + 2:
        return 0.6
    return 1.0


def _experience_tolerance(candidate_years: float) -> float:
    """How far above the candidate's years a requirement may sit.

    Strict for early careers, where a single year is a different level:
    under 1 year nothing above the candidate's own experience is accepted;
    1-3 years allows half a year; 3+ years allows one year.
    """
    if candidate_years < 1:
        return 0.0
    if candidate_years < 3:
        return 0.5
    return 1.0


_SENIOR_TITLE = re.compile(
    r"\b(?:senior|sr\.?|lead|principal|staff|manager|architect|head|director|vp|vice president|chief|expert)\b", re.I
)


def _seniority_alignment(title: str, candidate_years: float) -> float:
    lowered = title.casefold()
    implied = _seniority_experience(title)
    if implied is not None and implied > candidate_years + _experience_tolerance(candidate_years):
        return 0.45
    if candidate_years < 2 and _SENIOR_TITLE.search(lowered) and not _JUNIOR_TITLE.search(lowered):
        return 0.45
    if candidate_years >= 6 and re.search(r"\b(?:intern|trainee|entry|fresher|junior)\b", lowered):
        return 0.65
    return 1.0


def _match_reasons(
    role_fit: float,
    skill_fit: float,
    location_fit: float,
    experience_fit: float,
    required: float | None,
    intent: SearchIntent,
    job: JobLead,
    upper: float | None = None,
) -> tuple[str, ...]:
    reasons: list[str] = []
    if role_fit >= 0.38:
        reasons.append("Target-role match")
    if skill_fit > 0:
        reasons.append("Skill match")
    if intent.job_description:
        reasons.append("Compared with job description")
    if location_fit >= 0.7:
        if "remote" in job.location.casefold() and not any("remote" in value.casefold() for value in intent.locations):
            reasons.append("Remote available from your location")
        else:
            reasons.append("Location preference")
    if required is None:
        reasons.append("Experience requirement unverified")
    elif experience_fit >= 0.8:
        reasons.append("Experience fit")
    elif upper is not None and intent.experience_years >= upper + 2:
        reasons.append("Below your experience level")
    else:
        reasons.append(f"Requires about {required:g}+ years")
    if job.source_metadata.get("detail_unavailable"):
        reasons.insert(0, "Description unavailable - confirm skills on posting")
    if job.freshness_verified:
        reasons.append("Posting date verified")
    if job.source_validated:
        reasons.append("Validated API source")
    return tuple(reasons[:6]) or ("General profile relevance",)


# Why a lead was not shown; counted per source for the "Where these leads came from" panel.
INELIGIBLE_REASONS = ("search_page", "detail_blocked", "role", "skills", "experience", "experience_unstated",
                      "location", "remote", "company")


def _is_eligible(job: JobLead, intent: SearchIntent, config: SearchConfig | None) -> bool:
    return ineligible_reason(job, intent, config) is None


def ineligible_reason(job: JobLead, intent: SearchIntent, config: SearchConfig | None) -> str | None:
    """None when the lead may be shown, otherwise the first rule it fails."""
    if job.link_status == "search_results" or job.source_metadata.get("source_type") == "search_fallback":
        return "search_page"
    if re.search(r"\bsearch results for\b", job.description, flags=re.I):
        return "search_page"
    if _is_placeholder_description(job.description):
        # The portal blocked the detail page. Keep only a strong title, location
        # and seniority match; the score is capped and the lead is labelled so
        # the user knows to confirm skills on the posting itself.
        eligible = bool(
            job.source_metadata.get("detail_unavailable")
            and intent_role_fit(intent, job.title, "") >= 0.6
            and _location_fit(intent.locations, job.location, job.workplace_mode) >= 0.7
            and _seniority_alignment(job.title, intent.experience_years) >= 0.8
            # The title is the only seniority evidence: "Principal", "Lead" or
            # "Manager" imply years the candidate may not have.
            and (_seniority_experience(job.title) or 0.0) <= intent.experience_years + _experience_tolerance(intent.experience_years)
            and job.company.strip()
            and job.company.casefold() not in {"linkedin", "naukri", "naukri employer", "naukri search results", "linkedin search results"}
        )
        return None if eligible else "detail_blocked"
    if intent_role_fit(intent, job.title, job.description) < 0.38:
        return "role"
    families = candidate_families(intent.roles)
    work_fit = competency_fit(families, f"{job.title} {job.description}") if families else 0.0
    if intent.skills and _skill_fit(intent.skills, job.description) <= 0 and work_fit <= 0:
        return "skills"
    coverage, _ = _requirement_coverage(intent.skills, job.description)
    # When the posting clearly describes the candidate's kind of work, a few unlisted tools are not disqualifying.
    min_coverage = 0.2 if work_fit >= 0.5 else 0.4
    if coverage is not None and len(job_requirement_skills(job.description)) >= 4 and coverage < min_coverage:
        return "skills"
    early = intent.experience_years <= EARLY_CAREER_YEARS
    if early and _advanced_expertise_required(job.description):
        return "experience"
    if early and re.search(r"\b(?:mid[ -]senior level|seniority level\s+(?:senior|director|executive))\b", job.description, re.I):
        return "experience"
    if _location_fit(intent.locations, job.location, job.workplace_mode) < 0.7:
        return "location"
    if not job.company.strip() or job.company.casefold() in {"linkedin", "naukri", "naukri employer", "naukri search results", "linkedin search results"}:
        return "company"
    explicit_remote = any("remote" in location.casefold() for location in intent.locations)
    if config is not None and not config.include_remote and not explicit_remote and (job.workplace_mode == "remote" or re.search(r"\b(?:remote|worldwide|anywhere)\b", job.location, flags=re.I)):
        return "remote"
    if _seniority_alignment(job.title, intent.experience_years) < 0.8:
        return "experience"
    # The level came from the title or entry-level wording, not from stated years:
    # any "N+ years" in the text (even "preferred") outranks it.
    inferred = job.required_experience is None or job.source_metadata.get("experience_evidence") in {"title", "entry-level wording"}
    if early and inferred and _mentions_more_years(job.description, intent.experience_years):
        return "experience"
    if job.required_experience is None:
        if not early or job.source_metadata.get("experience_filtered"):
            return None
        # Freshers and up to 2 years: a posting that does not state the level it
        # needs is shown only when it is clearly entry-level, by its title
        # ("Junior", "Trainee", "Graduate") or its text ("freshers", "entry
        # level", "new grads"). Any "N+ years" above the candidate, even under
        # "preferred", means it is not an entry-level job.
        if _JUNIOR_TITLE.search(job.title) or _JUNIOR_SIGNAL.search(job.description):
            return None
        return "experience_unstated"
    if job.required_experience <= intent.experience_years + _experience_tolerance(intent.experience_years):
        return None
    return "experience"


# Up to this many years counts as early career: leads must show they are entry-level.
EARLY_CAREER_YEARS = 2.0
# Kept for callers that import it; early-career leads no longer pass on skills alone.
UNVERIFIED_MIN_SKILLS = 2
# An entry-level lead whose years are not stated scores below verified leads.
UNVERIFIED_EARLY_CAREER_CAP = 65


def _mentions_more_years(description: str, candidate_years: float) -> bool:
    """True when the posting asks for years of experience above the candidate's, anywhere."""
    limit = candidate_years + _experience_tolerance(candidate_years)
    for match in _EXPERIENCE_AMOUNT.finditer(description or ""):
        around = description[max(0, match.start() - 60):match.end() + 60]
        if not _EXPERIENCE_WORD.search(around) or _NOT_REQUIREMENT.search(around):
            continue
        low = match.group("low").casefold()
        years = float(_NUMBER_WORDS.get(low, low)) if low in _NUMBER_WORDS or re.fullmatch(r"\d+(?:\.\d+)?", low) else None
        if years is None:
            continue
        if match.group("unit").casefold().startswith(("m",)):
            years /= 12
        if years > limit:
            return True
    return False


RELATED_ROLE_WEIGHT = 0.85


def intent_role_fit(intent: SearchIntent, title: str, description: str) -> float:
    """Role match against the target roles, or (slightly lower) their alternative titles."""
    fit = _role_fit(intent.roles, title, description, intent.skills)
    if fit >= RELATED_ROLE_WEIGHT or not intent.related_roles:
        return fit
    if _other_job_family(intent, title):
        return fit  # "Product Lead" is related to a PM, but "Senior Product Designer" is design work
    related = _role_fit(intent.related_roles, title, description, intent.skills)
    return max(fit, round(RELATED_ROLE_WEIGHT * related, 3))


def _other_job_family(intent: SearchIntent, title: str) -> bool:
    """True when the posting's title belongs to a job family none of the candidate's roles belong to."""
    from .job_families import family_of

    posting = family_of(title)
    if posting is None:
        return False
    mine = {family.key for family in (family_of(role) for role in (*intent.roles, *intent.related_roles)) if family}
    return bool(mine) and posting.key not in mine


_NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15}
_NUM = r"\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen"
_EXPERIENCE_AMOUNT = re.compile(
    rf"(?<![\w.])(?P<low>{_NUM})\s*(?:\+|plus)?\s*(?:(?:-|–|—|to)\s*(?P<high>{_NUM})\s*\+?\s*)?(?P<unit>years?|yrs?|months?|mos?)\b", re.I
)
_OPTIONAL_SECTION = re.compile(
    r"\b(?:preferred|desirable|nice[ -]to[ -]have|good[ -]to[ -]have|bonus)\s+(?:skills|qualifications|requirements|experience)\b\s*[:\-]?"
    r"|\b(?:preferred|desirable|nice[ -]to[ -]have|good[ -]to[ -]have|benefits|perks|about us|about the company|who we are|our story)\s*:",
    re.I,
)
_REQUIRED_SECTION = re.compile(
    r"\b(?:basic|minimum|required|key)?\s*(?:requirements?|qualifications?|must[ -]haves?|what you(?:'ll| will)? need|"
    r"what we(?:'re| are) looking for|who you are|eligibility|responsibilities|experience|job description|skills)\s*:",
    re.I,
)
# A year count in these sentences is about the company, a degree or a contract.
_NOT_REQUIREMENT = re.compile(
    r"\b(?:old|ago|since|founded|established|in business|history|legacy|heritage|anniversary|serving|served|clients|customers|"
    r"degree|b\.?\s?tech|bachelor'?s?|master'?s?|diploma|graduation|course|programme|bond|contract|agreement|warranty|"
    r"tenure|duration|within|next|over the (?:past|last)|for the (?:past|last)|years of age|age limit)\b",
    re.I,
)
_COMPANY_VOICE = re.compile(r"\b(?:we|our company|our firm|the company)\s+(?:have|has|are|is|been)\b", re.I)
_CANDIDATE_VOICE = re.compile(
    r"\b(?:you|candidate|applicant|must|should|require[sd]?|requirement|need|looking for|seeking|minimum|at least|min\.?|experience\s*:|exp\s*:)\b",
    re.I,
)
_PREFERRED = re.compile(r"\b(?:prefer(?:red|ably)?|nice to have|good to have|a plus|is a plus|bonus|ideally|desirable|advantage(?:ous)?)\b", re.I)
_EXPERIENCE_WORD = re.compile(r"\b(?:experience[d]?|exp\.?|expertise|work(?:ing)? in|hands[ -]on|background)\b", re.I)
_JUNIOR_TITLE = re.compile(r"\b(?:intern(?:ship)?|trainee|fresher|junior|jr\.?|entry|graduate|apprentice|associate)\b", re.I)
_JUNIOR_SIGNAL = re.compile(
    r"\b(?:intern(?:ship)?|trainee|freshers?|fresh graduates?|entry[ -]level|new grad(?:uate)?s?|recent graduates?|"
    r"graduate (?:engineer|trainee|program(?:me)?)|apprentice(?:ship)?|campus (?:hire|hiring|recruitment)|"
    r"no (?:prior )?experience (?:is )?(?:required|needed|necessary))\b",
    re.I,
)
# LinkedIn "Seniority level" criteria and remote-board seniority labels.
_PORTAL_LEVELS = (
    (re.compile(r"seniority level\s*:?\s*internship", re.I), 0.0),
    (re.compile(r"seniority level\s*:?\s*entry level", re.I), 0.0),
    (re.compile(r"seniority level\s*:?\s*junior", re.I), 0.0),
    (re.compile(r"seniority level\s*:?\s*associate", re.I), 1.0),
    (re.compile(r"seniority level\s*:?\s*mid[ -]senior level", re.I), 3.0),
    (re.compile(r"(?<!seniority level )\bmid[ -]senior level\b", re.I), 3.0),
    (re.compile(r"seniority level\s*:?\s*director", re.I), 8.0),
    (re.compile(r"seniority level\s*:?\s*executive", re.I), 10.0),
)
_BOARD_LEVELS = {"entry-level": 0.0, "entry level": 0.0, "entry": 0.0, "junior": 0.0, "intern": 0.0, "internship": 0.0,
                 "mid-level": 2.0, "mid level": 2.0, "midweight": 2.0, "middle": 2.0, "mid": 2.0,
                 "senior": 4.0, "lead": 6.0, "manager": 5.0, "director": 8.0, "executive": 10.0, "exec": 10.0}


def _number(value: str) -> float:
    lowered = value.casefold()
    return float(_NUMBER_WORDS[lowered]) if lowered in _NUMBER_WORDS else float(value)


def _requirement_text(text: str) -> str:
    """Drop the preferred, benefits and company sections; keep everything else.

    Only the sections themselves are dropped, so requirements listed after an
    "About us" block are still read.
    """
    kept: list[str] = []
    position, keep = 0, True
    markers = sorted(
        [(m.start(), m.end(), False) for m in _OPTIONAL_SECTION.finditer(text)]
        + [(m.start(), m.end(), True) for m in _REQUIRED_SECTION.finditer(text)]
    )
    for start, end, is_required in markers:
        if start < position:
            continue
        if keep:
            kept.append(text[position:start])
        keep, position = is_required, (start if is_required else end)
    if keep:
        kept.append(text[position:])
    return " ".join(kept)


def experience_range(text: str) -> tuple[float | None, float | None]:
    """Minimum years a posting requires, and the top of its range if it gives one.

    Every year count stated as a requirement is read; the highest minimum
    wins, because "1-3 years overall, 3+ years of Spark" asks for 3. Counts in
    sentences about the company, a degree or a contract, and preferred
    qualifications, are ignored.
    """
    lows: list[float] = []
    highs: list[float] = []
    for sentence in re.split(r"(?<=[.;!?])\s+|\n+|•|·|\|", _requirement_text(text)):
        if not sentence.strip() or _PREFERRED.search(sentence):
            continue
        noise = _NOT_REQUIREMENT.search(sentence) or (_COMPANY_VOICE.search(sentence) and not _CANDIDATE_VOICE.search(sentence))
        # "Freshers or 1 year of experience" and "up to 2 years" both start at zero.
        open_to_freshers = bool(_JUNIOR_SIGNAL.search(sentence))
        for match in _EXPERIENCE_AMOUNT.finditer(sentence):
            ceiling = re.search(r"\b(?:up ?to|upto|less than|under|below|maximum|max\.?|not more than|at most)\s*$", sentence[:match.start()], re.I)
            months = match.group("unit").casefold().startswith(("month", "mo"))
            if noise and not re.search(r"experience\s*:|exp\s*:", sentence, re.I):
                continue
            if months and not _EXPERIENCE_WORD.search(sentence):
                continue  # "6 months internship" is a duration, not a requirement
            scale = 12.0 if months else 1.0
            low = _number(match.group("low")) / scale
            if low > 30:
                continue
            high = _number(match.group("high")) / scale if match.group("high") else None
            if ceiling or open_to_freshers:
                low, high = 0.0, high if high is not None else _number(match.group("low")) / scale
            lows.append(round(low, 2))
            if high is not None:
                highs.append(round(high, 2))
    if not lows:
        return None, None
    low = max(lows)
    high = max(highs) if highs else None
    return low, (high if high is not None and high >= low else None)


def _required_experience(text: str) -> float | None:
    return experience_range(text)[0]


def _portal_level(description: str, metadata: dict) -> float | None:
    for pattern, years in _PORTAL_LEVELS:
        if pattern.search(description):
            return years
    labels = metadata.get("seniority") or []
    if isinstance(labels, str):
        labels = [labels]
    levels = [_BOARD_LEVELS[str(label).casefold().strip()] for label in labels if str(label).casefold().strip() in _BOARD_LEVELS]
    return min(levels) if levels else None


def experience_requirement(title: str, description: str, metadata: dict | None = None) -> tuple[float | None, float | None, str]:
    """(minimum years, top of range, where it came from) for one posting.

    Evidence, strongest first: the posting text, the source API's structured
    field, the portal's seniority level, the job title, then entry-level words.
    """
    metadata = metadata or {}
    low, high = experience_range(f"{title}. {description}")
    if low is not None:
        return low, high, "posting"
    if metadata.get("no_experience_required"):
        return 0.0, None, "source"
    months = metadata.get("required_experience_months")
    if isinstance(months, (int, float)) and months >= 0:
        return round(float(months) / 12, 2), None, "source"
    level = _portal_level(description, metadata)
    if level is not None:
        return level, None, "portal level"
    implied = _seniority_experience(title)
    if implied is not None:
        return implied, None, "title"
    if _JUNIOR_SIGNAL.search(description):
        return 0.0, None, "entry-level wording"
    return None, None, "not stated"


_LEVEL_SUFFIX = re.compile(r"\b(?:sde|swe|engineer|developer|analyst|scientist|programmer)[\s-]*(?P<level>i{1,3}|iv|[1-4])\b", re.I)


def _seniority_experience(title: str) -> float | None:
    lowered = title.casefold()
    if re.search(r"\bassociate\s+(?:product\s+|project\s+)?manager\b", lowered):
        return 1.0
    for marker, years in (("intern", 0.0), ("internship", 0.0), ("trainee", 0.0), ("fresher", 0.0), ("apprentice", 0.0),
                          ("junior", 0.0), ("jr", 0.0), ("jr.", 0.0), ("entry", 0.0), ("graduate", 0.0)):
        if re.search(rf"(?<!\w){re.escape(marker)}(?!\w)", lowered):
            return years
    for marker, years in (("chief", 10.0), ("vice president", 10.0), ("vp", 10.0), ("director", 8.0), ("head", 8.0),
                          ("principal", 7.0), ("staff", 7.0), ("architect", 7.0), ("lead", 6.0), ("manager", 5.0),
                          ("senior", 4.0), ("sr", 4.0), ("sr.", 4.0), ("mid-level", 2.0), ("mid level", 2.0), ("intermediate", 2.0)):
        if re.search(rf"(?<!\w){re.escape(marker)}(?!\w)", lowered):
            return years
    level = _LEVEL_SUFFIX.search(lowered)
    if level:
        return {"i": 0.0, "1": 0.0, "ii": 2.0, "2": 2.0, "iii": 4.0, "3": 4.0, "iv": 6.0, "4": 6.0}[level.group("level")]
    return None


def _enrich_job_details(leads: list[JobLead], portal: str, adapter: PortalAdapter | None = None) -> list[JobLead]:
    """Fetch public detail text so experience checks use the actual posting.

    Leads that already carry a structured description (Naukri JSON) are kept
    as they are; a blocked detail page is recorded instead of silently
    discarding the lead later.
    """
    pending = [lead for lead in leads if _is_placeholder_description(lead.description)]
    if not pending:
        return leads
    def fetch(lead: JobLead) -> str:
        # Stop fetching details once the run's search budget is nearly spent or
        # the portal keeps refusing; remaining leads are kept, labelled as
        # "description unavailable", and ranked conservatively.
        if adapter is not None and (time.monotonic() > adapter.deadline - 2 or getattr(adapter, "_detail_failures", 0) >= DETAIL_FAILURE_LIMIT):
            return ""
        detail = _fetch_job_detail(lead, portal)
        if not detail and adapter is not None:
            adapter._record_failure("_detail_failures")
        return detail

    with ThreadPoolExecutor(max_workers=min(6, len(pending))) as executor:
        details = dict(zip((lead.url for lead in pending), executor.map(fetch, pending)))
    enriched: list[JobLead] = []
    for lead in leads:
        if lead.url not in details:
            enriched.append(lead)
        elif details[lead.url]:
            enriched.append(replace(lead, description=details[lead.url]))
        else:
            enriched.append(replace(lead, source_metadata={**lead.source_metadata, "detail_unavailable": True}))
    return enriched


def _is_placeholder_description(description: str) -> bool:
    return not description.strip() or bool(re.search(r"\bpublic listing matched\b", description, flags=re.I))


def _fetch_job_detail(lead: JobLead, portal: str) -> str:
    url = lead.url
    if portal == "linkedin":
        job_id_match = re.search(r"(?:-|/)(\d{7,})(?:\?|$)", url)
        if job_id_match:
            url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id_match.group(1)}"
    for attempt in range(2):
        try:
            response = http_client.get(url, headers=HEADERS, timeout=DETAIL_TIMEOUT_SECONDS)
            if getattr(response, "status_code", 200) == 429 and attempt == 0:
                # One polite retry when the portal asks clients to slow down.
                time.sleep(1.5)
                continue
            response.raise_for_status()
        except requests.RequestException:
            return ""
        return _extract_job_detail_text(response.text)
    return ""


def _extract_job_detail_text(page: str) -> str:
    parser = _JobDescriptionParser()
    parser.feed(page)
    fragments = [parser.text] if parser.text else []
    criteria = re.findall(r'class="[^"]*description__job-criteria-text[^"]*"[^>]*>(.*?)</span>', page, flags=re.I | re.S)
    text = _clean_html(" ".join((*fragments, *criteria)))
    if text:
        return text[:12000]
    json_description = re.search(r'"description"\s*:\s*"((?:\\.|[^"\\])*)"', page, flags=re.I | re.S)
    if json_description:
        try:
            return _clean_html(json.loads(f'"{json_description.group(1)}"'))[:12000]
        except (json.JSONDecodeError, TypeError):
            return _clean_html(json_description.group(1))[:12000]
    return ""


class _JobDescriptionParser(HTMLParser):
    """Keep an entire job-description container, including nested elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts: list[str] = []

    @property
    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.depth:
            if tag not in {"br", "hr", "img", "input", "meta", "link"}:
                self.depth += 1
            self.parts.append(" ")
        elif any(marker in (dict(attrs).get("class") or "") for marker in
                 ("show-more-less-html__markup", "description__text", "job-details")):
            self.depth = 1

    def handle_endtag(self, tag: str) -> None:
        if self.depth:
            self.depth -= 1
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self.depth:
            self.parts.append(data)


def _role_skill_query(role: str, skills: tuple[str, ...]) -> str:
    # Inferred skills are often alphabetical, so the first two can obscure a
    # relevant role search. Evaluate skills against each returned posting.
    return role.strip()


def _ordered_unique(values: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value.strip() for value in values if value and value.strip()))


def _signal_tokens(value: str) -> list[str]:
    stopwords = {"and", "or", "the", "for", "with", "role", "job"}
    tokens = re.findall(r"[a-z0-9+#]+", value.casefold().replace("/", " "))
    return [token for token in tokens if token not in stopwords and len(token) > 1]


_ROLE_PHRASES = (
    (r"\bfront[\s-]?end\b", "frontend"), (r"\bback[\s-]?end\b", "backend"),
    (r"\bfull[\s-]?stack\b", "fullstack"), (r"\bdev[\s-]?ops\b", "devops"),
    (r"\bml[\s-]?ops\b", "mlops"), (r"\bgen[\s-]?ai\b", "genai"),
    (r"\bsde\b", "software engineer"), (r"\bswe\b", "software engineer"),
    (r"\bartificial[\s-]+intelligence\b", "ai"), (r"\bnatural language processing\b", "nlp"),
)
# Seniority words decide eligibility separately; they must not stop
# "Senior Data Analyst" from matching "Data Analyst II".
_SENIORITY_TOKENS = {
    "senior", "sr", "junior", "jr", "lead", "principal", "staff", "associate", "intern", "trainee", "fresher",
    "entry", "level", "graduate", "head", "chief", "i", "ii", "iii", "iv", "1", "2", "3",
}
_ROLE_SYNONYMS = {
    "developer": "engineer", "dev": "engineer", "programmer": "engineer", "engineering": "engineer",
    "engineers": "engineer", "developers": "engineer", "scientist": "science", "scientists": "science",
    "analytics": "analyst", "analysis": "analyst", "analysts": "analyst", "consultants": "consultant",
}
_GENERIC_ROLE_TOKENS = {"engineer", "analyst", "manager", "consultant", "specialist", "executive", "associate", "officer"}


def _role_tokens(value: str) -> set[str]:
    text = value.casefold()
    for pattern, replacement in _ROLE_PHRASES:
        text = re.sub(pattern, replacement, text)
    tokens = {_ROLE_SYNONYMS.get(token, token) for token in _signal_tokens(text)} - _SENIORITY_TOKENS
    if "ml" in tokens:
        tokens.remove("ml")
        tokens.update({"machine", "learning"})
    if "ai" in tokens and "engineer" in tokens:
        tokens.discard("engineer")
        tokens.add("ai_builder")
    return tokens


def get_adapters(names: tuple[str, ...]) -> list[PortalAdapter]:
    from .employer_boards import EmployerBoardsAdapter
    from .job_sources import ArbeitnowAdapter, HimalayasAdapter, RemotiveAdapter
    from .partner_sources import PARTNER_ADAPTERS

    registry: dict[str, object] = {
        "careers": EmployerBoardsAdapter,
        "remotive": RemotiveAdapter,
        "arbeitnow": ArbeitnowAdapter,
        "himalayas": HimalayasAdapter,
        "linkedin": LinkedInAdapter,
        "naukri": NaukriAdapter,
        **PARTNER_ADAPTERS,
    }
    # Fresh instances per call: adapters carry per-run deadline and failure state.
    return [registry[name]() for name in names if name in registry]  # type: ignore[operator]


def _fallback_search_links(
    portal: str,
    intent: SearchIntent,
    config: SearchConfig,
    url_builder,
) -> list[JobLead]:
    leads: list[JobLead] = []
    for role in intent.roles[: config.max_jobs_per_portal]:
        for location in (intent.locations or ("India",))[:2]:
            url = url_builder(role, location, config, intent.experience_years)
            leads.append(
                JobLead(
                    portal=portal,
                    title=role,
                    company=f"{portal.title()} search results",
                    location=location,
                    url=url,
                    description=f"Search results for {role} in {location} ({_experience_label(intent.experience_years)})",
                    workplace_mode="remote" if "remote" in location.casefold() else "unknown",
                    link_status="search_results",
                    source_metadata={"source_type": "search_fallback", "freshness_requested_days": config.freshness_days},
                )
            )
    return leads[: config.max_jobs_per_portal]


def portal_search_links(
    roles: tuple[str, ...], locations: tuple[str, ...], experience_years: float = 0.0, freshness_days: int = 14,
) -> list[dict[str, str]]:
    """Ready-made searches on portals that have no public job API.

    Indeed, Foundit and WorkIndia do not offer a job-search API to third
    parties, and their sites block automated access. Instead of scraping them,
    the dashboard opens the same search (role, city, recency, experience) on
    the portal itself. Their listings can also reach the leads table through
    Google for Jobs (JSearch) when ``JOB_AGENT_JSEARCH_API_KEY`` is set.
    """
    links: list[dict[str, str]] = []
    years = _whole_years(experience_years)
    indeed_level = "&sc=0kf%3Aexplvl%28ENTRY_LEVEL%29%3B" if experience_years < 2 else ""
    for role in roles[:2]:
        for location in (locations or ("India",))[:2]:
            remote = location.strip().casefold() in {"remote", "work from home", "wfh", "anywhere"}
            city = "India" if remote else location.strip()
            city_slug = re.sub(r"[^a-z0-9]+", "-", city.casefold()).strip("-") or "india"
            # WorkIndia city pages use official city names (jobs-in-bengaluru).
            city_slug = {"bangalore": "bengaluru", "bombay": "mumbai", "calcutta": "kolkata", "madras": "chennai"}.get(city_slug, city_slug)
            query = f"{role} remote" if remote else role
            label = f"{role} · {'Remote' if remote else city}"
            from .locations import resolve

            place = resolve(location)
            if remote or place.in_india:
                # Naukri shows its results only in a browser, so it is offered here too.
                naukri_place = "India" if remote else location
                links.append({"portal": "naukri", "label": label,
                              "url": _naukri_search_url(role, naukri_place, SearchConfig(freshness_days=max(1, min(freshness_days, 30))), experience_years)})
            links.extend((
                {"portal": "indeed", "label": label, "url": f"https://in.indeed.com/jobs?q={quote_plus(query)}&l={quote_plus(city)}&fromage={max(1, min(freshness_days, 14))}{indeed_level}"},
                {"portal": "foundit", "label": label, "url": f"https://www.foundit.in/srp/results?query={quote_plus(query)}&locations={quote_plus(city)}&experienceRanges={years}~{years}"},
                {"portal": "workindia", "label": label, "url": f"https://www.workindia.in/jobs-in-{city_slug}/"},
            ))
    unique: dict[str, dict[str, str]] = {}
    for link in links:
        unique.setdefault(link["url"], link)
    return list(unique.values())[:16]


def _linkedin_location(location: str) -> tuple[str, str]:
    """LinkedIn has no place called "Remote"; search India with the remote filter.

    Other places are sent in full ("Kolkata, West Bengal, India",
    "London, United Kingdom") so LinkedIn finds the right city.
    """
    from .locations import resolve

    place = resolve(location)
    if place.kind == "remote":
        return "India", "&f_WT=2"
    return place.search_text, ""


def _linkedin_search_url(role: str, location: str, config: SearchConfig, experience_years: float = 0.0) -> str:
    search_location, remote_filter = _linkedin_location(location)
    return (
        "https://www.linkedin.com/jobs/search/"
        f"?keywords={quote_plus(role)}&location={quote_plus(search_location)}"
        f"&f_TPR=r{max(1, config.freshness_days) * 86400}&f_E={quote_plus(_linkedin_experience_filter(experience_years))}{remote_filter}"
    )


def _naukri_place(location: str) -> str:
    """Naukri takes one city, state or "india"."""
    from .locations import resolve

    place = resolve(location)
    return "india" if place.kind == "country" else place.short


def _naukri_search_url(role: str, location: str, config: SearchConfig, experience_years: float = 0.0) -> str:
    slug = quote_plus(role).replace("+", "-").lower()
    loc = quote_plus(_naukri_place(location)).replace("+", "-").lower()
    return f"https://www.naukri.com/{slug}-jobs-in-{loc}?jobAge={config.freshness_days}&experience={_whole_years(experience_years)}"


def _linkedin_experience_filter(experience_years: float) -> str:
    if experience_years < 1:
        return "1,2"
    if experience_years < 3:
        return "2,3"
    if experience_years < 7:
        return "3,4"
    return "4,5"


def _whole_years(experience_years: float) -> int:
    """Portal experience filters take whole years. Round down: 1.5 years must
    search as 1, not 2, or the portal returns jobs above the candidate."""
    return max(0, min(int(experience_years), 30))


def _level_filter_metadata(experience_years: float, portal: str) -> dict:
    """Marks leads whose search the portal already filtered by experience.

    Naukri returns only jobs whose range includes the given years. LinkedIn's
    Internship/Entry level/Associate filter is trusted below 2 years.
    """
    trusted = portal == "naukri" or (portal == "linkedin" and experience_years < 2)
    return {"experience_filtered": True, "searched_experience_years": experience_years} if trusted else {}


def _experience_label(experience_years: float) -> str:
    if experience_years < 1:
        return "internship/entry level"
    return f"about {experience_years:g} years experience"


def _first_match(text: str, pattern: str) -> str:
    match = re.search(pattern, text, flags=re.I | re.S)
    return match.group(1) if match else ""


def _clean_html(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value)
    return html.unescape(re.sub(r"\s+", " ", value)).strip()


def _clean_json_text(value: str) -> str:
    # json.loads decodes \uXXXX escapes without corrupting UTF-8 text such as
    # "Bengaluru – Hybrid" (unicode_escape produced mojibake).
    try:
        decoded = json.loads(f'"{value}"')
    except (json.JSONDecodeError, TypeError):
        decoded = value
    return html.unescape(str(decoded)).strip()
