from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timedelta

from .agent import JobHuntingAgent
from .config import load_config
from .reports import render_ats_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Resume-driven job hunting agent")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command in ("score", "search", "run"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("--resume", required=True, help="Path to PDF, DOCX, TXT, or MD resume")
        subparser.add_argument("--config", default="config.toml", help="Path to TOML config")
        if command == "run":
            subparser.add_argument("--once", action="store_true", help="Run once and exit")
            subparser.add_argument("--daily-at", help="Run daily at HH:MM local time")

    serve_parser = subparsers.add_parser("serve")
    serve_parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"), help="Host for the web UI")
    serve_parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")), help="Port for the web UI")

    check_parser = subparsers.add_parser(
        "check-sources", help="Search every job source once and show which ones answer, without a resume")
    check_parser.add_argument("--role", action="append", required=True, help="Target role, e.g. 'Data Scientist' (repeatable)")
    check_parser.add_argument("--location", action="append", default=[], help="City or Remote (repeatable)")
    check_parser.add_argument("--skill", action="append", default=[], help="Skill (repeatable)")
    check_parser.add_argument("--experience", type=float, default=1.0, help="Years of experience")

    args = parser.parse_args()
    if args.command == "serve":
        _serve(args.host, args.port)
        return
    if args.command == "check-sources":
        raise SystemExit(check_sources(args.role, args.location, args.skill, args.experience))

    config = load_config(args.config)
    agent = JobHuntingAgent(config)

    if args.command == "score":
        _, report = agent.score(args.resume)
        print(render_ats_report(report))
        return

    if args.command == "search":
        _, report, jobs = agent.search(args.resume)
        print(f"ATS score: {report.score}/100")
        for job in jobs:
            print(f"- [{job.portal}] {job.title} | {job.location} | {job.url}")
        return

    if args.command == "run":
        if args.once or not args.daily_at:
            _run_once(agent, args.resume)
            return
        _run_daily(agent, args.resume, args.daily_at)


def _run_once(agent: JobHuntingAgent, resume_path: str) -> None:
    report, jobs, results, improved_resume = agent.run(resume_path)
    print(f"ATS score: {report.score}/100")
    print(f"Jobs discovered: {len(jobs)}")
    print(f"Application actions: {len(results)}")
    if improved_resume.get("docx_path"):
        print(f"Improved resume: {improved_resume['docx_path']}")
    for result in results:
        print(f"- {result.status}: {result.job.title} ({result.job.portal}) -> {result.detail}")


def _run_daily(agent: JobHuntingAgent, resume_path: str, daily_at: str) -> None:
    hour, minute = _parse_hhmm(daily_at)
    print(f"Scheduler active. Daily run time: {hour:02d}:{minute:02d}")
    while True:
        now = datetime.now()
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)
        seconds = (next_run - now).total_seconds()
        print(f"Next run at {next_run.isoformat(timespec='minutes')}")
        time.sleep(seconds)
        _run_once(agent, resume_path)


def _parse_hhmm(value: str) -> tuple[int, int]:
    try:
        hour_text, minute_text = value.split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
    except ValueError as exc:
        raise SystemExit("--daily-at must be in HH:MM format") from exc
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise SystemExit("--daily-at must be a valid 24-hour time")
    return hour, minute


def _serve(host: str, port: int) -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit("Install web dependencies with: pip install -e '.[dev,docs]'") from exc

    uvicorn.run("job_hunting_agent.web:app", host=host, port=port, reload=False)


def check_sources(roles: list[str], locations: list[str], skills: list[str], experience: float) -> int:
    """Query each job source once and print whether it answered. Exit code 1 when none did."""
    from concurrent.futures import ThreadPoolExecutor

    from . import source_health
    from .config import SearchConfig
    from .models import CandidateProfile
    from .portals import SearchIntent, get_adapters

    intent = SearchIntent(tuple(roles), tuple(skills), tuple(locations or ["India"]), experience)
    config = SearchConfig()
    profile = CandidateProfile(target_roles=tuple(roles), locations=intent.locations, skills=tuple(skills), experience_years=experience)
    deadline = time.monotonic() + 45

    def probe(adapter) -> tuple[str, str, str, int, float]:
        name = getattr(adapter, "name", "source")
        enabled = getattr(adapter, "enabled", None)
        if callable(enabled) and not enabled():
            return name, "disabled", "no API key set", 0, 0.0
        adapter.deadline = deadline
        started = time.monotonic()
        error = ""
        try:
            leads = adapter.search(intent, config, profile)
            error = str(getattr(adapter, "last_error", "") or "")
        except Exception as exc:  # report, do not crash the check
            leads, error = [], type(exc).__name__
        status, detail = source_health.classify(name, started, len(leads), error)
        return name, status, detail, len(leads), time.monotonic() - started

    with ThreadPoolExecutor(max_workers=6) as executor:
        rows = list(executor.map(probe, get_adapters(config.portals)))
    print(f"Roles: {', '.join(roles)} | Locations: {', '.join(intent.locations)} | Experience: {experience:g} years\n")
    print(f"{'Source':<12}{'Status':<14}{'Leads':>6}  {'Seconds':>7}  Detail")
    for name, status, detail, count, seconds in rows:
        print(f"{name:<12}{status:<14}{count:>6}  {seconds:>7.1f}  {detail}")
    answered = [row for row in rows if row[1] in source_health.ANSWERED]
    enabled = [row for row in rows if row[1] != "disabled"]
    print()
    if not answered:
        print("No job source answered. Check the internet connection, VPN, proxy or firewall on this machine.")
        return 1
    print(f"{len(answered)} of {len(enabled)} enabled sources answered.")
    return 0
