"""AI help for job search (OpenAI, gpt-6-luna by default, and Perplexity) and company research (Perplexity).

Three features, each optional and each falling back to the normal search when AI
is off, over budget or fails:

1. Search titles: the model suggests a few more job titles for the candidate's
   roles and level. Every title is checked (level, job family) before it is searched.
2. Web search fallback: when a run finds few jobs, OpenAI and Perplexity both search
   the web (at the same time) for open postings on employers' own careers pages; the
   results are merged and de-duplicated. Every link then goes through the same checks
   as any other lead (live link, role, level, location, skills).
3. Company research: recent news, funding, products, leadership and hiring trends
   for a lead's company, with sources. Perplexity when its key is set, otherwise
   OpenAI web search. Cached per company and shared by every student.

No student CV or answers are sent by these features: only job titles, skills,
locations, years of experience and company names.
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

import requests

from . import ai_store, http_client, llm_client, ops_db
from .models import JobLead

if TYPE_CHECKING:
    from .portals import SearchIntent

logger = logging.getLogger(__name__)

TITLES_TTL = 7 * 24 * 3600
WEB_SEARCH_TTL = 6 * 3600
# Job boards whose listings we may not republish; their searches are offered as links instead.
BLOCKED_HOSTS = (
    "indeed.", "naukri.", "instahyre.", "foundit.", "monster", "glassdoor.", "shine.com", "workindia.", "timesjobs.",
    "linkedin.com", "apna.co", "iimjobs.", "hirist.", "cutshort.", "wellfound.", "angel.co", "internshala.", "freshersworld.",
    "simplyhired.", "ziprecruiter.", "jooble.", "adzuna.", "careerjet.", "talent.com", "jobrapido.", "google.com",
)


def _on(name: str, default: str = "on") -> bool:
    return os.getenv(name, default).strip().lower() not in {"off", "false", "0", "no"}


def _band(years: float) -> str:
    return "0-1" if years < 1 else "1-2" if years < 2 else "2-5" if years < 5 else "5-9" if years < 9 else "9+"


# ----------------------------------------------------------------- 1. search titles
def expand_titles(intent: SearchIntent) -> SearchIntent:
    """Add up to 3 checked, AI-suggested job titles to the search."""
    if not _on("JOB_AGENT_AI_SEARCH_TITLES") or not llm_client.enabled_for("search") or not intent.roles:
        return intent
    key = "titles:" + ai_store.digest(sorted(r.casefold() for r in intent.roles), _band(intent.experience_years), list(intent.skills[:8]))
    stored = ai_store.cached(key, TITLES_TTL)
    titles = stored.get("titles") if stored else None
    if titles is None:
        parsed = llm_client.call_json(
            "search_titles",
            instructions=(
                "Suggest other job titles that Indian employers use for the same job as the candidate's target roles, "
                "at the candidate's experience level. Only titles for the same kind of work; never a more senior level "
                "than the experience allows; no company names. Return at most 6 short titles as they appear in job ads."
            ),
            data={"target roles": ", ".join(intent.roles), "experience years": f"{intent.experience_years:g}",
                  "skills": ", ".join(intent.skills[:12])},
            schema={"type": "object", "properties": {"titles": {"type": "array", "items": {"type": "string"}}},
                    "required": ["titles"], "additionalProperties": False},
            schema_name="search_titles", group="search", max_output_tokens=300, timeout=(5, 20),
        )
        titles = [str(item) for item in (parsed or {}).get("titles", []) if isinstance(item, str)]
        if parsed is not None:
            ai_store.cache(key, {"titles": titles})
    accepted = checked_titles(titles or [], intent)[:3]
    if not accepted:
        return intent
    searches = list(intent.query_roles)
    # The candidate's own roles first, then the AI titles, then the other alternatives.
    head = [title for title in searches if title.casefold() in {role.casefold() for role in intent.roles}]
    rest = [title for title in searches if title not in head]
    combined = list(dict.fromkeys([*head, *accepted, *rest]))[:10]
    return replace(intent, search_roles=tuple(combined), related_roles=tuple(dict.fromkeys((*intent.related_roles, *accepted))))


def checked_titles(titles: list[str], intent: SearchIntent) -> list[str]:
    from .job_families import family_of
    from .portals import _experience_tolerance, _seniority_alignment, _seniority_experience

    known = {title.casefold() for title in (*intent.roles, *intent.query_roles, *intent.related_roles)}
    families = {family.key for family in (family_of(role) for role in intent.roles) if family}
    out: list[str] = []
    for raw in titles:
        title = " ".join(str(raw).split()).strip(" .,-")
        if not (3 <= len(title) <= 60) or len(title.split()) > 6 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 &/+().,'-]*", title):
            continue
        if title.casefold() in known or title.casefold() in {item.casefold() for item in out}:
            continue
        implied = _seniority_experience(title)
        if implied is not None and implied > intent.experience_years + _experience_tolerance(intent.experience_years):
            continue
        if _seniority_alignment(title, intent.experience_years) < 0.8:
            continue
        family = family_of(title)
        if families and family is not None and family.key not in families:
            continue  # a different kind of job
        out.append(title)
    return out


# ----------------------------------------------------------------- 2. web search fallback
def _allowed_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    host = (parsed.hostname or "").casefold()
    return parsed.scheme == "https" and bool(host) and not any(blocked in host for blocked in BLOCKED_HOSTS)


_JOB_SEARCH_PROMPT = (
    "Search the web for job postings that are open now and match the roles, locations and experience below. "
    "Use only postings on the employer's own careers page or its applicant-tracking system (for example "
    "Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Workday, Zoho Recruit or Keka). Never return job "
    "boards or aggregators such as LinkedIn, Naukri, Indeed, Instahyre, Foundit, Glassdoor or Shine. Only "
    "return postings you actually found, with the exact posting URL; never guess a URL. For each, copy the "
    "experience the posting asks for and its key requirements in the summary. Prefer postings from the "
    "last 30 days. Return at most {limit}."
)
_JOB_FIELDS = ("title", "company", "location", "url", "experience", "summary", "posted")


def job_search_providers() -> list[str]:
    """Which AI services search for jobs: OpenAI and/or Perplexity, each with its own switch."""
    if not _on("JOB_AGENT_AI_WEB_SEARCH") or os.getenv("JOB_AGENT_LLM", "on").strip().lower() in {"off", "false", "0"}:
        return []
    providers = []
    if llm_client.enabled_for("search"):
        providers.append("openai")
    if os.getenv("JOB_AGENT_PERPLEXITY_API_KEY", "").strip() and _on("JOB_AGENT_PERPLEXITY_JOB_SEARCH"):
        providers.append("perplexity")
    return providers


def web_search_jobs(intent: SearchIntent, limit: int = 10) -> list[JobLead]:
    """Open postings on employers' own careers pages, found by AI web search (unverified until checked).

    OpenAI and Perplexity search at the same time; each finds different postings, so
    both lists are merged, taking turns, and duplicates (same link, or same title at
    the same company) are dropped. Each provider's answer is cached for 6 hours and
    shared by every student searching the same roles, places and level.
    """
    providers = job_search_providers()
    if not providers or not intent.roles:
        return []
    locations = list(intent.locations[:3]) or ["India"]
    data = {"roles": ", ".join(intent.query_roles[:4]), "locations": ", ".join(locations),
            "experience years": f"{intent.experience_years:g}", "skills": ", ".join(intent.skills[:10])}
    digest = ai_store.digest(sorted(r.casefold() for r in intent.query_roles[:4]), sorted(l.casefold() for l in locations), _band(intent.experience_years))
    if len(providers) == 1:
        results = [_provider_jobs(providers[0], digest, data, limit)]
    else:
        with ThreadPoolExecutor(max_workers=len(providers)) as pool:
            # Copy the context so the signed-in user (budget, usage records) reaches each thread.
            futures = [pool.submit(contextvars.copy_context().run, _provider_jobs, name, digest, data, limit) for name in providers]
            results = [future.result() for future in futures]
    leads: list[JobLead] = []
    seen_urls: set[str] = set()
    seen_jobs: set[tuple[str, str]] = set()
    for index in range(max((len(items) for items in results), default=0)):
        for provider, items in zip(providers, results):
            if index >= len(items):
                continue
            lead = _web_lead(items[index], provider, seen_urls, seen_jobs)
            if lead:
                leads.append(lead)
    return leads[: limit * len(providers)]


def _provider_jobs(provider: str, digest: str, data: dict[str, str], limit: int) -> list[dict]:
    """One provider's job list for this search, from the cache when it is fresh."""
    key = ("websearch:" if provider == "openai" else "websearch-perplexity:") + digest
    stored = ai_store.cached(key, WEB_SEARCH_TTL)
    if stored and isinstance(stored.get("jobs"), list):
        return [item for item in stored["jobs"] if isinstance(item, dict)][:limit]
    try:
        parsed = _openai_job_search(data, limit) if provider == "openai" else _perplexity_job_search(data, limit)
    except Exception as exc:  # one provider failing never stops the other
        logger.info("AI web job search failed (%s, %s)", provider, type(exc).__name__)
        return []
    jobs = [item for item in (parsed or {}).get("jobs", []) if isinstance(item, dict)] if isinstance(parsed, dict) else []
    if parsed is not None:
        ai_store.cache(key, {"jobs": jobs})
    return jobs[:limit]


def _openai_job_search(data: dict[str, str], limit: int) -> dict | None:
    return llm_client.call_json(
        "web_job_search",
        instructions=_JOB_SEARCH_PROMPT.format(limit=limit),
        data=data,
        schema={"type": "object", "properties": {"jobs": {"type": "array", "items": {
            "type": "object",
            "properties": {name: {"type": "string"} for name in _JOB_FIELDS},
            "required": list(_JOB_FIELDS), "additionalProperties": False}}},
            "required": ["jobs"], "additionalProperties": False},
        schema_name="web_job_search", group="search",
        tools=[{"type": "web_search"}], max_tool_calls=int(os.getenv("JOB_AGENT_AI_WEB_SEARCH_MAX_CALLS", "3") or 3),
        max_output_tokens=2500, timeout=(5, 60),
    )


def _perplexity_job_search(data: dict[str, str], limit: int) -> dict | None:
    return _perplexity_call(
        "web_job_search_perplexity",
        [_JOB_SEARCH_PROMPT.format(limit=limit),
         'Return only one JSON object: {"jobs": [{"title": "", "company": "", "location": "", "url": "", '
         '"experience": "", "summary": "", "posted": ""}]}. Use an empty list when you find nothing.'],
        data, [], data_limit=300,
    )


def _web_lead(item: dict, provider: str, seen_urls: set[str], seen_jobs: set[tuple[str, str]]) -> JobLead | None:
    url = str(item.get("url") or "").strip()
    title = " ".join(str(item.get("title") or "").split())[:120]
    company = " ".join(str(item.get("company") or "").split())[:80]
    same_job = (title.casefold(), company.casefold())
    if not title or not company or not _allowed_url(url) or url.casefold().rstrip("/") in seen_urls or same_job in seen_jobs:
        return None
    seen_urls.add(url.casefold().rstrip("/"))
    seen_jobs.add(same_job)
    experience = str(item.get("experience") or "").strip()
    description = " ".join(part for part in (str(item.get("summary") or "").strip(),
                                             f"Experience required: {experience}." if experience else "") if part)
    return JobLead(
        portal="web", title=title, company=company, location=" ".join(str(item.get("location") or "").split())[:120],
        url=url, description=description[:3000], source_id="web-" + ai_store.digest(url)[:16],
        source_metadata={"found_by": "web", "source_type": "ai_web_search", "search_provider": provider,
                         "posted_text": str(item.get("posted") or "")[:40],
                         "provider_attribution": "Found by web search on the employer's site"},
    )


# ----------------------------------------------------------------- 3. company research
RESEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "recent_news": {"type": "array", "items": {"type": "string"}},
        "funding": {"type": "string"},
        "products": {"type": "array", "items": {"type": "string"}},
        "leadership": {"type": "array", "items": {"type": "string"}},
        "hiring_trends": {"type": "array", "items": {"type": "string"}},
        "talking_points": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "recent_news", "funding", "products", "leadership", "hiring_trends", "talking_points"],
    "additionalProperties": False,
}
_RESEARCH_PROMPT = (
    "Research the company below for a job seeker preparing to apply for the role named. Use current web sources. "
    "Give: a two-sentence summary of what the company does; up to 4 recent news items (with month and year); its "
    "latest funding or financial status if public (or 'Not found'); main products or services; current leadership "
    "(CEO and relevant heads, with titles); hiring trends such as teams or locations it is growing; and 3 talking "
    "points the candidate could use in a cover letter or interview. Report only what the sources say, write 'Not "
    "found' when unsure, and never guess. If several companies share the name, use the one that matches the role "
    "and location."
)


def research_provider() -> str:
    if os.getenv("JOB_AGENT_PERPLEXITY_API_KEY", "").strip() and _on("JOB_AGENT_COMPANY_RESEARCH"):
        return "perplexity"
    if llm_client.enabled_for("research") and _on("JOB_AGENT_COMPANY_RESEARCH"):
        return "openai"
    return ""


def company_key(company: str) -> str:
    name = re.sub(r"\b(?:pvt|private|ltd|limited|llp|inc|llc|corp(?:oration)?|technologies|solutions|india)\b\.?", " ", company.casefold())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", name).split()) or company.casefold().strip()


def company_research(company: str, role: str = "", location: str = "", *, refresh: bool = False) -> dict[str, Any] | None:
    company = " ".join(str(company or "").split())[:120]
    if not company:
        return None
    provider = research_provider()
    if not provider:
        return None
    ttl = float(os.getenv("JOB_AGENT_COMPANY_RESEARCH_TTL_DAYS", "7") or 7) * 86400
    key = "company:" + company_key(company)
    if not refresh:
        stored = ai_store.cached(key, ttl)
        if stored:
            return stored
    data = {"company": company, "role": role[:120] or "not given", "location": location[:120] or "India"}
    sources: list[str] = []
    if provider == "perplexity":
        parsed = _perplexity_json(data, sources)
    else:
        parsed = llm_client.call_json(
            "company_research", instructions=_RESEARCH_PROMPT, data=data, schema=RESEARCH_SCHEMA, schema_name="company_research",
            group="research", tools=[{"type": "web_search"}], max_tool_calls=3, max_output_tokens=1500, timeout=(5, 60),
            sources_out=sources,
        )
    research = _clean_research(parsed)
    if not research:
        return None
    payload = {"company": company, "provider": provider, "research": research, "sources": sources[:12], "fetched_at": time.time()}
    ai_store.cache(key, payload)
    return payload


def _clean_research(parsed: Any) -> dict[str, Any] | None:
    if not isinstance(parsed, dict) or not str(parsed.get("summary") or "").strip():
        return None
    text = lambda value, size=600: " ".join(str(value or "").split())[:size]  # noqa: E731
    items = lambda value: [text(item, 300) for item in (value or []) if isinstance(item, str) and item.strip()][:6]  # noqa: E731
    return {
        "summary": text(parsed.get("summary"), 800), "recent_news": items(parsed.get("recent_news")), "funding": text(parsed.get("funding"), 300),
        "products": items(parsed.get("products")), "leadership": items(parsed.get("leadership")),
        "hiring_trends": items(parsed.get("hiring_trends")), "talking_points": items(parsed.get("talking_points")),
    }


def _perplexity_json(data: dict[str, str], sources: list[str]) -> dict[str, Any] | None:
    """Perplexity Agent API: one web-grounded answer, asked to return the research JSON."""
    return _perplexity_call(
        "company_research",
        [_RESEARCH_PROMPT, "Return only one JSON object with these keys: " + ", ".join(RESEARCH_SCHEMA["required"])
         + ". Lists are arrays of short strings."],
        data, sources,
    )


def _perplexity_call(feature: str, prompt: list[str], data: dict[str, str], sources: list[str], *, data_limit: int = 400) -> dict[str, Any] | None:
    """One Perplexity Agent API call that returns a JSON object; usage and cost are recorded under `feature`."""
    key = os.getenv("JOB_AGENT_PERPLEXITY_API_KEY", "").strip()
    user = llm_client.CURRENT_USER.get()
    if not key:
        return None
    if not llm_client.budget_state(user)["allowed"]:
        llm_client._emit(feature, "skipped_budget", user)
        return None
    endpoint = os.getenv("JOB_AGENT_PERPLEXITY_ENDPOINT", "https://api.perplexity.ai/v1/agent").strip()
    body: dict[str, Any] = {"input": "\n\n".join([
        *prompt, llm_client.DATA_POLICY,
        *(llm_client.data_block(label, value, data_limit) for label, value in data.items())])}
    model = os.getenv("JOB_AGENT_PERPLEXITY_MODEL", "").strip()
    if model:
        body["model"] = model
    else:
        body["preset"] = os.getenv("JOB_AGENT_PERPLEXITY_PRESET", "low").strip() or "low"
    started, ok, cost, tokens_in, tokens_out = time.monotonic(), False, 0.0, 0, 0
    try:
        response = http_client.post(endpoint, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                                    json=body, timeout=(5, 60))
        response.raise_for_status()
        payload = response.json()
        usage = payload.get("usage") or {}
        tokens_in, tokens_out = int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)
        reported = (usage.get("cost") or {}).get("total_cost") if isinstance(usage.get("cost"), dict) else None
        cost = float(reported) if isinstance(reported, (int, float)) else float(os.getenv("JOB_AGENT_PERPLEXITY_COST_PER_CALL", "0.01") or 0.01)
        sources.extend(_urls_in(payload))
        parsed = _json_object(_output_text(payload))
        ok = isinstance(parsed, dict)
        return parsed if ok else None
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        logger.info("Perplexity %s failed (%s)", feature, type(exc).__name__)  # never the URL or key
        return None
    finally:
        try:
            ops_db.record_llm_usage(feature, user_email=user, input_tokens=tokens_in, output_tokens=tokens_out, cost_usd=cost, ok=ok)
        except Exception:
            pass
        llm_client._emit(feature, "ok" if ok else "failed", user, latency_ms=round((time.monotonic() - started) * 1000), cost_usd=cost)


def _output_text(payload: dict[str, Any]) -> str:
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    parts = [content.get("text", "") for item in payload.get("output", []) or [] if isinstance(item, dict)
             for content in item.get("content", []) or [] if isinstance(content, dict) and isinstance(content.get("text"), str)]
    if parts:
        return "\n".join(parts)
    choices = payload.get("choices") or []
    return str(((choices[0] or {}).get("message") or {}).get("content") or "") if choices else ""


def _json_object(text: str) -> dict[str, Any] | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(text[start:end + 1])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _urls_in(value: Any, found: list[str] | None = None) -> list[str]:
    """Source URLs anywhere in the response (citations, search results, annotations)."""
    found = [] if found is None else found
    if isinstance(value, dict):
        for name, item in value.items():
            if name in {"url", "link"} and isinstance(item, str) and item.startswith(("http://", "https://")) and item not in found:
                found.append(item)
            elif name == "citations" and isinstance(item, list):
                found.extend(url for url in item if isinstance(url, str) and url.startswith("http") and url not in found)
            else:
                _urls_in(item, found)
    elif isinstance(value, list):
        for item in value:
            _urls_in(item, found)
    return found
