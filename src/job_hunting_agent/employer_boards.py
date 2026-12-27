"""Openings straight from company career pages (Greenhouse, Lever and Ashby).

Many product companies hiring in India publish every opening through their
applicant-tracking system's public job-board API. These APIs are documented
for exactly this use (showing a company's openings on other sites), need no
key and return the full posting, so a lead from here links to the employer's
own application page and its experience and skills can be checked.

Boards are fetched in parallel and cached for a while: a company's openings
are the same for every user, so one fetch serves every search in that window.
A board that no longer exists (HTTP 404) is skipped.
"""

from __future__ import annotations

import html
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING

import requests

from . import http_client
from .models import CandidateProfile, JobLead

if TYPE_CHECKING:
    from .config import SearchConfig
    from .portals import SearchIntent

HEADERS = {"Accept": "application/json", "User-Agent": "JobHuntingAgent/1.0"}
TIMEOUT = (4, 12)
BOARD_TTL_SECONDS = 2 * 60 * 60
MAX_WORKERS = 8

# (system, board slug, company name). Companies with offices or remote roles
# open to India. Add more here; a wrong slug only costs one 404 per two hours.
EMPLOYER_BOARDS: tuple[tuple[str, str, str], ...] = (
    ("greenhouse", "stripe", "Stripe"),
    ("greenhouse", "databricks", "Databricks"),
    ("greenhouse", "okta", "Okta"),
    ("greenhouse", "mongodb", "MongoDB"),
    ("greenhouse", "elastic", "Elastic"),
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "twilio", "Twilio"),
    ("greenhouse", "datadog", "Datadog"),
    ("greenhouse", "cloudflare", "Cloudflare"),
    ("greenhouse", "airbnb", "Airbnb"),
    ("greenhouse", "coinbase", "Coinbase"),
    ("greenhouse", "rubrik", "Rubrik"),
    ("greenhouse", "samsara", "Samsara"),
    ("greenhouse", "hackerrank", "HackerRank"),
    ("greenhouse", "commerceiq", "CommerceIQ"),
    ("greenhouse", "britive", "Britive"),
    ("greenhouse", "prophecysimpledatalabs", "Prophecy"),
    ("greenhouse", "netradyne", "Netradyne"),
    ("greenhouse", "postman", "Postman"),
    ("greenhouse", "browserstack", "BrowserStack"),
    ("greenhouse", "druva", "Druva"),
    ("greenhouse", "phonepe", "PhonePe"),
    ("greenhouse", "groww", "Groww"),
    ("lever", "acceldata", "Acceldata"),
    ("lever", "ConverseNow", "ConverseNow"),
    ("lever", "getzuma", "Zuma"),
    ("lever", "cred", "CRED"),
    ("lever", "meesho", "Meesho"),
    ("ashby", "anyscale", "Anyscale"),
    ("ashby", "cartesia", "Cartesia"),
    ("ashby", "genera", "Genera"),
)


@dataclass(frozen=True)
class _Posting:
    title: str
    company: str
    location: str
    url: str
    description: str
    posted_at: str
    remote: bool
    employment_type: str
    system: str


_cache: dict[tuple[str, str], tuple[float, tuple[_Posting, ...]]] = {}
_cache_lock = threading.Lock()


def _text(value: object) -> str:
    raw = html.unescape(str(value or ""))
    raw = re.sub(r"<\s*(?:br|/p|/li|/h\d)\s*/?\s*>", "\n", raw, flags=re.I)
    return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()


def _iso_from_ms(value: object) -> str:
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _greenhouse(slug: str, company: str) -> list[_Posting]:
    payload = http_client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
                              headers=HEADERS, timeout=TIMEOUT)
    if payload.status_code == 404:
        return []
    payload.raise_for_status()
    postings: list[_Posting] = []
    for record in (payload.json() or {}).get("jobs") or []:
        if not isinstance(record, dict):
            continue
        location = str((record.get("location") or {}).get("name") or "")
        offices = ", ".join(str(item.get("name") or "") for item in record.get("offices") or [] if isinstance(item, dict))
        where = location if not offices or offices in location else f"{location}; {offices}"
        postings.append(_Posting(
            title=str(record.get("title") or "").strip(), company=company, location=where,
            url=str(record.get("absolute_url") or ""), description=_text(record.get("content"))[:12000],
            posted_at=str(record.get("updated_at") or record.get("first_published") or ""),
            remote=bool(re.search(r"\bremote\b", where, re.I)), employment_type="unknown", system="greenhouse",
        ))
    return postings


def _lever(slug: str, company: str) -> list[_Posting]:
    payload = http_client.get(f"https://api.lever.co/v0/postings/{slug}?mode=json", headers=HEADERS, timeout=TIMEOUT)
    if payload.status_code == 404:
        return []
    payload.raise_for_status()
    records = payload.json()
    postings: list[_Posting] = []
    for record in records if isinstance(records, list) else []:
        if not isinstance(record, dict):
            continue
        categories = record.get("categories") or {}
        locations = [str(item) for item in categories.get("allLocations") or [] if item] or [str(categories.get("location") or "")]
        lists = " ".join(f"{item.get('text', '')}: {_text(item.get('content'))}" for item in record.get("lists") or [] if isinstance(item, dict))
        description = " ".join(part for part in (str(record.get("descriptionPlain") or ""), lists, str(record.get("additionalPlain") or "")) if part)
        workplace = str(record.get("workplaceType") or "")
        postings.append(_Posting(
            title=str(record.get("text") or "").strip(), company=company, location="; ".join(locations),
            url=str(record.get("hostedUrl") or ""), description=description[:12000],
            posted_at=_iso_from_ms(record.get("createdAt")), remote=workplace.casefold() == "remote",
            employment_type=str(categories.get("commitment") or "unknown"), system="lever",
        ))
    return postings


def _ashby(slug: str, company: str) -> list[_Posting]:
    payload = http_client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", headers=HEADERS, timeout=TIMEOUT)
    if payload.status_code == 404:
        return []
    payload.raise_for_status()
    postings: list[_Posting] = []
    for record in (payload.json() or {}).get("jobs") or []:
        if not isinstance(record, dict) or record.get("isListed") is False:
            continue
        secondary = [str(item.get("location") or "") for item in record.get("secondaryLocations") or [] if isinstance(item, dict)]
        where = "; ".join(item for item in [str(record.get("location") or ""), *secondary] if item)
        postings.append(_Posting(
            title=str(record.get("title") or "").strip(), company=company, location=where,
            url=str(record.get("jobUrl") or ""), description=str(record.get("descriptionPlain") or _text(record.get("descriptionHtml")))[:12000],
            posted_at=str(record.get("publishedAt") or ""), remote=bool(record.get("isRemote")),
            employment_type=str(record.get("employmentType") or "unknown"), system="ashby",
        ))
    return postings


_READERS = {"greenhouse": _greenhouse, "lever": _lever, "ashby": _ashby}


def board_postings(system: str, slug: str, company: str) -> tuple[_Posting, ...]:
    """One company's openings, cached for BOARD_TTL_SECONDS."""
    key = (system, slug)
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and cached[0] > now:
            return cached[1]
    postings = tuple(item for item in _READERS[system](slug, company) if item.title and item.url.startswith("https://"))
    with _cache_lock:
        _cache[key] = (now + BOARD_TTL_SECONDS, postings)
    return postings


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def configured_boards() -> tuple[tuple[str, str, str], ...]:
    """The built-in list plus JOB_AGENT_EMPLOYER_BOARDS ("greenhouse:slug:Company, lever:slug:Company")."""
    import os

    extra: list[tuple[str, str, str]] = []
    for item in os.getenv("JOB_AGENT_EMPLOYER_BOARDS", "").split(","):
        parts = [part.strip() for part in item.split(":")]
        if len(parts) >= 2 and parts[0].casefold() in _READERS and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", parts[1]):
            extra.append((parts[0].casefold(), parts[1], parts[2] if len(parts) > 2 and parts[2] else parts[1]))
    return tuple(dict.fromkeys((*EMPLOYER_BOARDS, *extra)))


class EmployerBoardsAdapter:
    """Company career pages: openings published by the employers themselves."""

    name = "careers"

    def __init__(self, boards: tuple[tuple[str, str, str], ...] | None = None) -> None:
        self.boards = boards if boards is not None else configured_boards()
        self.last_error = ""

    def search(self, intent: SearchIntent, config: SearchConfig, profile: CandidateProfile) -> list[JobLead]:
        del profile
        from .job_sources import _matches_intent
        from .portals import _location_fit

        deadline = getattr(self, "deadline", float("inf"))
        errors: list[str] = []

        def fetch(board: tuple[str, str, str]) -> tuple[_Posting, ...]:
            if time.monotonic() > deadline - 3:
                return ()
            try:
                return board_postings(*board)
            except (requests.RequestException, ValueError, TypeError) as exc:
                errors.append(type(exc).__name__)
                return ()

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            results = list(pool.map(fetch, self.boards))
        if errors and not any(results):
            self.last_error = errors[-1]
        leads: list[JobLead] = []
        seen: set[str] = set()
        limit = max(config.max_jobs_per_portal, 1) * 3
        for postings in results:
            for posting in postings:
                if posting.url in seen or not _matches_intent(posting.title, "", intent):
                    continue
                mode = "remote" if posting.remote else "unknown"
                # Most boards list every country; keep only openings in the chosen places.
                if _location_fit(intent.locations, posting.location, mode) < 0.7:
                    continue
                seen.add(posting.url)
                leads.append(JobLead(
                    portal=self.name, title=posting.title, company=posting.company, location=posting.location,
                    url=posting.url, description=posting.description, posted_at=posting.posted_at,
                    workplace_mode=mode, employment_type=posting.employment_type.casefold().replace(" ", "_") or "unknown",
                    source_validated=True,
                    source_metadata={"source_type": "employer_board", "source_attribution": f"{posting.company} careers ({posting.system.title()})"},
                ))
        return leads[:limit]
