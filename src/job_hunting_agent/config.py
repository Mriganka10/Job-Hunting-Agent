from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .models import CandidateProfile


# Direct sources first so that when the same job appears on an aggregator the
# original posting wins de-duplication. Keyed partner sources (adzuna,
# careerjet, jooble) are skipped automatically when no key is configured.
DEFAULT_PORTALS: tuple[str, ...] = (
    "himalayas", "remotive", "arbeitnow", "linkedin", "naukri", "careers",
    "jobicy", "remoteok", "adzuna", "careerjet", "jooble", "jsearch",
)


@dataclass(frozen=True)
class SearchConfig:
    max_jobs_per_portal: int = 10
    freshness_days: int = 14
    include_remote: bool = True
    validate_job_links: bool = True
    portals: tuple[str, ...] = DEFAULT_PORTALS


@dataclass(frozen=True)
class EmailConfig:
    smtp_host: str = ""
    smtp_port: int = 587
    username: str = ""
    password: str = ""
    from_email: str = ""


@dataclass(frozen=True)
class ApplicationConfig:
    mode: str = "draft"
    cover_letter_tone: str = "concise"
    data_dir: str = "data"
    resume_page_target: int = 2
    tailor_each_job: bool = True


@dataclass(frozen=True)
class AppConfig:
    profile: CandidateProfile
    search: SearchConfig
    application: ApplicationConfig
    email: EmailConfig


def load_config(path: str | Path) -> AppConfig:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    profile_data = data.get("profile", {})
    search_data = data.get("search", {})
    application_data = data.get("application", {})
    email_data = data.get("email", {})

    return AppConfig(
        profile=CandidateProfile(
            name=profile_data.get("name", ""),
            email=profile_data.get("email", ""),
            phone=profile_data.get("phone", ""),
            linkedin_profile_url=profile_data.get("linkedin_profile_url", ""),
            naukri_profile_url=profile_data.get("naukri_profile_url", ""),
            target_roles=tuple(profile_data.get("target_roles", ())),
            locations=tuple(profile_data.get("locations", ())),
            skills=tuple(profile_data.get("skills", ())),
            experience_years=max(0.0, float(profile_data.get("experience_years", 0) or 0)),
            job_description=str(profile_data.get("job_description", "") or ""),
        ),
        search=SearchConfig(
            max_jobs_per_portal=int(search_data.get("max_jobs_per_portal", 10)),
            freshness_days=int(search_data.get("freshness_days", 14)),
            include_remote=bool(search_data.get("include_remote", True)),
            validate_job_links=bool(search_data.get("validate_job_links", True)),
            portals=tuple(search_data.get("portals", DEFAULT_PORTALS)),
        ),
        application=ApplicationConfig(
            mode=application_data.get("mode", "draft"),
            cover_letter_tone=application_data.get("cover_letter_tone", "concise"),
            data_dir=application_data.get("data_dir", "data"),
            resume_page_target=max(1, min(int(application_data.get("resume_page_target", 2)), 3)),
            tailor_each_job=bool(application_data.get("tailor_each_job", True)),
        ),
        email=EmailConfig(
            smtp_host=email_data.get("smtp_host", ""),
            smtp_port=int(email_data.get("smtp_port", 587)),
            username=email_data.get("username", ""),
            password=email_data.get("password", ""),
            from_email=email_data.get("from_email", profile_data.get("email", "")),
        ),
    )
