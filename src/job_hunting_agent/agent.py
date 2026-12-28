from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import asdict
from dataclasses import replace
import contextvars
import logging
import os
import time

from .apply import apply_to_jobs
from .ats import score_resume
from .config import AppConfig
from .models import ApplicationResult, AtsReport, JobLead, Resume
from .job_validation import deduplicate_job_leads, validate_job_leads
from .portals import build_search_intent, get_adapters, rank_job_leads
from . import source_health
from .resume_templates import recommend_template
from .reports import write_ats_report, write_run_summary
from .resume import parse_resume
from .resume_builder import ADDITION_STATUS_MESSAGES, job_skill_additions_report, write_improved_resume
from .performance_cache import ats_cache_key, load_ats_result, resume_fingerprint, save_ats_result, tailored_artifact_id


SEARCH_EXECUTOR = ThreadPoolExecutor(
    max_workers=max(1, int(os.getenv("JOB_AGENT_SEARCH_WORKERS", "6"))),
    thread_name_prefix="job-search",
)
SCORING_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ats-score")
# Upper bound for the whole portal search. Portals that have not answered by
# then are skipped for this run instead of holding the user's request open.
SEARCH_BUDGET_SECONDS = max(10.0, float(os.getenv("JOB_AGENT_SEARCH_BUDGET_SECONDS", "45")))
logger = logging.getLogger(__name__)


# Leads from different sources within this many match points count as equally
# good, so the list alternates sources instead of showing one board's run.
SOURCE_MIX_MARGIN = 8


def diversify_sources(jobs: list[JobLead], margin: int = SOURCE_MIX_MARGIN) -> list[JobLead]:
    """Reorder ranked leads so one source does not crowd out the others.

    The best lead always comes first. After that, when the next lead is from
    the same source as the previous one and another source has a lead within
    ``margin`` match points of it, that lead goes first. A clearly better
    lead is never pushed below a clearly worse one.
    """
    remaining = list(jobs)
    ordered: list[JobLead] = []
    while remaining:
        pick = 0
        if ordered and remaining[0].portal == ordered[-1].portal:
            floor = (remaining[0].match_score or 0) - margin
            for index, job in enumerate(remaining[1:], start=1):
                if (job.match_score or 0) < floor:
                    break
                if job.portal != ordered[-1].portal:
                    pick = index
                    break
        ordered.append(remaining.pop(pick))
    return ordered


class JobHuntingAgent:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.timings: dict[str, object] = {}
        # Per-source yield, latency and outcome for production metrics.
        self._source_stats: dict[str, dict[str, object]] = {}

    def score(self, resume_path: str) -> tuple[Resume, AtsReport]:
        fingerprint = resume_fingerprint(resume_path)
        cache_key = ats_cache_key(fingerprint, self.config.profile)
        cached = load_ats_result(self.config.application.data_dir, cache_key)
        if cached is not None:
            write_ats_report(cached[1], self.config.application.data_dir)
            return cached
        resume = parse_resume(resume_path)
        report = score_resume(resume, self.config.profile)
        save_ats_result(self.config.application.data_dir, cache_key, resume, report)
        write_ats_report(report, self.config.application.data_dir)
        return resume, report

    def search(self, resume_path: str) -> tuple[Resume, AtsReport, list[JobLead]]:
        started = time.monotonic()
        self.timings = {}
        self._source_stats = {}
        # ATS scoring (which may call an LLM) runs alongside the portal search
        # instead of delaying it; the search only needs the parsed resume.
        score_future = SCORING_EXECUTOR.submit(contextvars.copy_context().run, self.score, resume_path)
        resume = self._resume_for_search(resume_path, score_future)
        self.timings["parse"] = round(time.monotonic() - started, 2)
        intent = build_search_intent(resume, self.config.profile)
        intent = self._with_ai_titles(intent)
        self.timings["searched_titles"] = list(intent.query_roles)  # type: ignore[assignment]
        adapters = get_adapters(self.config.search.portals)
        jobs: list[JobLead] = []
        if adapters:
            deadline = time.monotonic() + SEARCH_BUDGET_SECONDS
            for adapter in adapters:
                adapter.deadline = deadline
            futures = {
                SEARCH_EXECUTOR.submit(contextvars.copy_context().run, self._search_adapter, adapter, intent): getattr(adapter, "name", "portal")
                for adapter in adapters
            }
            done, pending = wait(futures, timeout=SEARCH_BUDGET_SECONDS + 5)
            for future in futures:  # submission order keeps portal registry order
                if future in done:
                    jobs.extend(future.result())
            for adapter in adapters:
                name = getattr(adapter, "name", "portal")
                stats = self._source_stats.setdefault(name, {"leads": 0, "seconds": None, "status": "timeout"})
                if name in {futures[future] for future in pending}:
                    stats["status"] = "timeout"
            self.timings["sources"] = self._source_stats  # type: ignore[assignment]
            self.timings["search_health"] = source_health.run_health(self._source_stats)  # type: ignore[assignment]
            if self.timings["search_health"] != "ok":
                failing = {name: f"{item.get('status')} {item.get('detail') or ''}".strip()
                           for name, item in self._source_stats.items() if item.get("status") not in (*source_health.ANSWERED, "disabled")}
                logger.warning("Job search health %s; sources not answering: %s", self.timings["search_health"], failing)
            if pending:
                self.timings["skipped_portals"] = sorted(futures[future] for future in pending)  # type: ignore[assignment]
                logger.warning("Job search budget reached; skipped slow portals: %s", ", ".join(futures[future] for future in pending))
        self.timings["search"] = round(time.monotonic() - started, 2)
        jobs = deduplicate_job_leads(jobs)
        jobs = validate_job_leads(jobs, self.config.search)
        self.timings["validation"] = round(time.monotonic() - started, 2)
        report = score_future.result()[1]
        self.timings["ats"] = round(time.monotonic() - started, 2)
        rejections: dict[str, dict[str, int]] = {}
        ranked = rank_job_leads(jobs, intent, resume, self.config.search, rejections)
        self.timings["ranking"] = round(time.monotonic() - started, 2)
        cap = self.config.search.max_jobs_per_portal
        counts: dict[str, int] = {}
        limited: list[JobLead] = []
        overflow: list[JobLead] = []
        for job in ranked:
            if counts.get(job.portal, 0) >= cap:
                overflow.append(job)
                continue
            counts[job.portal] = counts.get(job.portal, 0) + 1
            limited.append(job)
        # The per-source limit keeps one board from crowding out the others.
        # When the others found little, show more good matches instead of
        # hiding them: fill up to three times the limit from the best of the rest
        # (every one of them passed the same role, level, location and skill checks).
        room = max(0, cap * 3 - len(limited))
        if room and overflow:
            limited = sorted([*limited, *overflow[:room]], key=lambda job: job.match_score, reverse=True)
        limited = diversify_sources(limited)
        web_valid, web_ranked = self._web_search_fallback(intent, resume, jobs, limited, rejections)
        if web_ranked:
            known = {job.url.casefold() for job in limited}
            fresh = [job for job in web_ranked if job.url.casefold() not in known][: max(0, cap * 3 - len(limited)) or cap]
            limited = sorted([*limited, *fresh], key=lambda job: job.match_score, reverse=True)
        self._record_source_yield([*jobs, *web_valid], [*ranked, *web_ranked], limited, rejections)
        return resume, report, limited

    def _with_ai_titles(self, intent):
        """AI-suggested extra titles (checked for level and job family); the search works without them."""
        try:
            from .ai_search import expand_titles

            return expand_titles(intent)
        except Exception as exc:  # AI help must never break a run
            logger.info("AI search titles skipped (%s)", type(exc).__name__)
            return intent

    def _web_search_fallback(self, intent, resume, jobs, shown, rejections):
        """When a run finds few jobs, search employers' own careers pages with AI web search.
        Each lead then passes the same link, role, level, location and skill checks as any other."""
        minimum = int(os.getenv("JOB_AGENT_AI_WEB_SEARCH_MIN_LEADS", "8") or 8)
        if len(shown) >= minimum:
            return [], []
        started = time.monotonic()
        try:
            from .ai_search import web_search_jobs

            found = web_search_jobs(intent)
        except Exception as exc:
            logger.info("AI web search skipped (%s)", type(exc).__name__)
            return [], []
        stats = self._source_stats.setdefault("web", {})
        stats.update({"leads": len(found), "seconds": round(time.monotonic() - started, 2), "status": "ok" if found else "empty"})
        if not found:
            return [], []
        known = {job.url.casefold() for job in jobs}
        valid = validate_job_leads(deduplicate_job_leads([job for job in found if job.url.casefold() not in known]), self.config.search)
        return valid, rank_job_leads(valid, intent, resume, self.config.search, rejections)

    def _record_source_yield(
        self, valid: list[JobLead], matched: list[JobLead], shown: list[JobLead],
        rejections: dict[str, dict[str, int]] | None = None,
    ) -> None:
        """Per source: valid (live, de-duplicated) leads, leads that passed the fit
        checks, leads shown, and why the others were not shown.

        Leads are counted against the source that found them, not the portal they
        link to: a Google for Jobs (JSearch) lead may point at Indeed or LinkedIn.
        """
        for label, leads in (("valid", valid), ("matched", matched), ("shown", shown)):
            tally: dict[str, int] = {}
            for job in leads:
                source = str(job.source_metadata.get("found_by") or job.portal)
                tally[source] = tally.get(source, 0) + 1
            for name, stats in self._source_stats.items():
                stats[label] = tally.get(name, 0)
        for name, stats in self._source_stats.items():
            stats["not_shown"] = dict((rejections or {}).get(name, {}))

    def _with_additions(self, job: JobLead, resume: Resume) -> JobLead:
        """Attach the job's Additional Skills plus why the list is what it is."""
        report = job_skill_additions_report(resume, self.config.profile, job)
        return replace(
            job,
            tailored_resume_id=tailored_artifact_id(job),
            additional_skills=tuple(report["skills"]),
            source_metadata={
                **job.source_metadata,
                "additional_skills_status": report["status"],
                "additional_skills_message": ADDITION_STATUS_MESSAGES.get(str(report["status"]), ""),
            },
        )

    def _resume_for_search(self, resume_path: str, score_future) -> Resume:
        """Parsed resume for search intent without waiting for ATS scoring."""
        try:
            cached = load_ats_result(
                self.config.application.data_dir, ats_cache_key(resume_fingerprint(resume_path), self.config.profile)
            )
            return cached[0] if cached is not None else parse_resume(resume_path)
        except Exception:
            return score_future.result()[0]

    def _search_adapter(self, adapter, intent) -> list[JobLead]:
        started = time.monotonic()
        name = getattr(adapter, "name", "portal")
        stats: dict[str, object] = {"leads": 0, "seconds": None, "status": "running"}
        self._source_stats[name] = stats
        enabled = getattr(adapter, "enabled", None)
        if callable(enabled) and not enabled():
            stats.update(status="disabled", seconds=0.0)
            return []
        error = ""
        leads: list[JobLead] = []
        try:
            leads = [
                replace(job, source_metadata={**job.source_metadata, "found_by": name})
                for job in adapter.search(intent, self.config.search, self.config.profile)
            ]
            error = str(getattr(adapter, "last_error", "") or "")
            return leads
        except Exception as exc:
            logger.exception("Portal adapter %s failed", name)
            error = type(exc).__name__
            return []
        finally:
            # Name the real cause (answered empty, blocked, rate-limited, unreachable)
            # instead of reporting every zero as "no postings".
            status, detail = source_health.classify(name, started, len(leads), error)
            stats.update(leads=len(leads), status=status, detail=detail, seconds=round(time.monotonic() - started, 2))
            log = logger.info if status in source_health.ANSWERED else logger.warning
            log("Portal %s: %s%s, %d leads in %.1fs", name, status, f" ({detail})" if detail else "", len(leads), time.monotonic() - started)

    def run(
        self, resume_path: str, *, build_documents: bool = True
    ) -> tuple[AtsReport, list[JobLead], list[ApplicationResult], dict[str, object]]:
        run_started = time.monotonic()
        resume, report, jobs = self.search(resume_path)
        jobs = [self._with_additions(job, resume) if self.config.application.tailor_each_job else job for job in jobs]
        # The agent picks the ATS template that suits the candidate; the user can switch later.
        template, template_reason = recommend_template(self.config.profile.experience_years, report.role_profile)
        if build_documents:
            tailored_jobs = jobs if self.config.application.tailor_each_job else []
            improved_resume = write_improved_resume(
                resume, report, self.config.profile, self.config.application.data_dir, tailored_jobs,
                page_target=self.config.application.resume_page_target, template=template,
            )
            generated_ids = {
                str(item.get("job_id")): str(item.get("artifact_id"))
                for item in improved_resume.get("tailored_resumes", []) if isinstance(item, dict)
            }
            jobs = [replace(job, tailored_resume_id=generated_ids.get(job.stable_id, job.tailored_resume_id)) for job in jobs]
        else:
            improved_resume = {
                "artifact_id": "base",
                "status": "preparing",
                "tailored_resumes": [],
                "_resume_snapshot": asdict(resume),
                "_resume_hash": resume_fingerprint(resume_path),
            }
        improved_resume.update({"template": template, "recommended_template": template, "template_reason": template_reason})
        results = apply_to_jobs(jobs, resume, report, self.config)
        write_run_summary(resume, report, jobs, results, self.config.application.data_dir)
        self.timings = {**getattr(self, "timings", {}), "total": round(time.monotonic() - run_started, 2)}
        logger.info("Agent run timings (cumulative seconds): %s", self.timings)
        return report, jobs, results, improved_resume
