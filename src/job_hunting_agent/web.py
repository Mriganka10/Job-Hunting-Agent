from __future__ import annotations

import shutil
import hashlib
import hmac
import base64
import json
from html import escape as html_escape
import os
import contextvars
import logging
import re
import secrets
import smtplib
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from fastapi import BackgroundTasks, Body, Cookie, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .agent import JobHuntingAgent
from .config import DEFAULT_PORTALS, AppConfig, ApplicationConfig, EmailConfig, SearchConfig
from .db import mark_own_resume as db_mark_own_resume  # noqa: E402
from .db import (
    active_run_id,
    run_profile_summary,
    active_schedules,
    clear_user_profile,
    count_runs,
    run_history,
    set_active_run,
    best_mock_test_percent,
    complete_mock_test,
    create_mock_test,
    latest_mock_tests,
    mock_test_question_history,
    mock_test_record,
    complete_mock_interview_session,
    create_mock_interview_session,
    disable_schedule,
    email_verification,
    ensure_user,
    account_name,
    set_account_name,
    init_db,
    latest_runs,
    latest_mock_interviews,
    mock_interview_session,
    mock_interview_question_history,
    mutate_run_payload,
    normalize_email,
    record_run,
    run_for_user,
    save_email_verification,
    save_user_profile,
    save_otp,
    save_schedule,
    schedule_for_user,
    update_schedule_status,
    user_profile,
)
from .models import AtsReport, CandidateProfile, JobLead, Resume
from .job_pagination import DEFAULT_JOB_PAGE_SIZE, paginate_jobs
from .interview_evaluator import evaluate_interview
from .interview_questions import build_question_groups, interview_level, select_question_sequence
from .interview_coding import CODING_SLOTS, add_coding_questions, is_technical_interview
from .interview_job_context import build_job_fit_group, job_interview_focus, select_job_interview_sequence
from .partner_sources import REQUEST_CONTEXT, RequestContext, active_job_sources, partner_status
from .portals import portal_search_links
from .mock_test import DIFFICULTIES as MOCK_TEST_DIFFICULTIES, LENGTHS as MOCK_TEST_LENGTHS, build_mock_test, grade_mock_test, profile_terms, public_questions
from .interview_evaluator import evaluate_interview
from .performance_cache import cached_document, document_cache_key
from .resume_builder import write_base_resume, write_tailored_resume
from .resume_validation import change_summary
from .scheduler_backend import delete_user_schedule, upsert_user_schedule, uses_eventbridge_scheduler
from .storage import StoredObject, download_file, mirror_artifacts, presigned_download_url, upload_file
from . import approvals, llm_client, metrics, ops_db, privacy, proctor, quotas
from .guardrails import RateLimited, enforce as enforce_limit
from .quotas import QuotaExceeded
from .llm_client import start_run_budget

# In the web app every AI call that sends a student's CV or answers needs that student's AI consent.
llm_client.ALLOW_ANONYMOUS = False
from fastapi.responses import JSONResponse

app = FastAPI(title="Job Hunting Agent")
SCHEDULE_TIMEZONE = "Asia/Kolkata"
# Admins: every @kairozcorporation.com email (JOB_AGENT_ADMIN_DOMAINS) plus JOB_AGENT_ADMIN_EMAILS (see access.py).
ADMIN_EMAILS = {item.strip().lower() for item in os.getenv("JOB_AGENT_ADMIN_EMAILS", "").split(",") if item.strip()}
from . import access  # noqa: E402
REQUIRE_CONSENT = os.getenv("JOB_AGENT_REQUIRE_CONSENT", "true").strip().lower() not in {"false", "0", "off", "no"}


@app.exception_handler(RateLimited)
def _rate_limited(_: Request, exc: RateLimited) -> JSONResponse:
    metrics.emit("rate_limited", persist=False, limit=exc.name)
    minutes = max(1, round(exc.retry_after / 60))
    return JSONResponse(
        {"detail": f"Too many requests. Please try again in about {minutes} minute{'s' if minutes != 1 else ''}.", "retry_after": exc.retry_after},
        status_code=429,
        headers={"Retry-After": str(exc.retry_after)},
    )


@app.exception_handler(QuotaExceeded)
def _quota_exceeded(_: Request, exc: QuotaExceeded) -> JSONResponse:
    metrics.emit("quota_exceeded", persist=False, limit=exc.name)
    return JSONResponse(
        {"detail": exc.usage["message"], "retry_after": exc.retry_after, "quota": exc.usage},
        status_code=429,
        headers={"Retry-After": str(exc.retry_after)},
    )


@app.exception_handler(approvals.ApprovalError)
def _approval_error(_: Request, exc: approvals.ApprovalError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)


ACCOUNT_HEADER = "x-jha-account"


# Pages and calls allowed before the details form is filled in.
_DETAILS_OPEN_PREFIXES = ("/welcome", "/api/details", "/api/auth/", "/api/access/", "/request-access", "/privacy",
                          "/api/account/", "/static/", "/health", "/login", "/register", "/favicon")


def _details_gate_open(path: str) -> bool:
    return path.startswith(_DETAILS_OPEN_PREFIXES)


@app.middleware("http")
async def _observe_requests(request: Request, call_next):
    started = time.monotonic()
    status = 500
    session = request.cookies.get(SESSION_COOKIE)
    claimed = request.headers.get(ACCOUNT_HEADER, "").strip()
    if claimed and session:
        # A page opened for one account, still open after someone else signed
        # in on this browser, must not read or write the new account's data.
        signed_in = current_user_email(session)
        if signed_in and normalize_email(claimed) != signed_in:
            return JSONResponse(
                {"detail": "This browser is now signed in to a different account. The page will reload."},
                status_code=409, headers={"X-JHA-Account-Changed": "1", "Cache-Control": "no-store"},
            )
    signed_in_user = current_user_email(session) if session else None
    if signed_in_user and access.needs_details(signed_in_user) and not _details_gate_open(request.url.path):
        # Everyone except Kairoz staff fills in their details once before using the tool.
        if request.method == "GET" and not request.url.path.startswith("/api/"):
            return RedirectResponse("/welcome", status_code=303)
        return JSONResponse({"detail": "Fill in your details first.", "details": "required"}, status_code=428)
    # AI calls made while serving this request belong to this user (spend caps and AI consent).
    ai_user = llm_client.CURRENT_USER.set(signed_in_user or "")
    try:
        response = await call_next(request)
        status = response.status_code
    finally:
        llm_client.CURRENT_USER.reset(ai_user)
        route = request.scope.get("route")
        metrics.observe_request(getattr(route, "path", "unmatched"), status, time.monotonic() - started)
    # Pages and data of a signed-in user are never stored by the browser or any
    # proxy: Back after signing out, or a shared cache, must not show them to
    # the next person. Endpoints that set their own caching keep it.
    if session and not request.url.path.startswith("/static/") and "cache-control" not in response.headers:
        response.headers["Cache-Control"] = "no-store"
        vary = response.headers.get("Vary", "")
        if "cookie" not in vary.casefold():
            response.headers["Vary"] = f"{vary}, Cookie" if vary else "Cookie"
    # Baseline security headers for every page and API response.
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), payment=()")
    if COOKIE_SECURE:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


TRUSTED_PROXY_HOPS = max(1, int(os.getenv("JOB_AGENT_TRUSTED_PROXY_HOPS", "2")))  # CloudFront + ALB


def _client_ip(request: Request | None) -> str:
    """Client IP for rate limits, read from the right of X-Forwarded-For.

    The leftmost entries can be forged by the caller; CloudFront appends the
    real viewer IP and the ALB appends CloudFront's, so with the default two
    trusted hops the viewer IP is second from the right.
    """
    if request is None:
        return ""
    parts = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    if parts:
        return parts[-TRUSTED_PROXY_HOPS if len(parts) >= TRUSTED_PROXY_HOPS else 0][:64]
    return (request.client.host if request.client else "")[:64]


def require_admin(session_cookie: str | None) -> str:
    user_email = require_user(session_cookie)
    if not access.is_admin(user_email):
        raise HTTPException(status_code=403, detail="Admin access required.")
    return user_email

DATA_DIR = Path("data")
UPLOAD_DIR = DATA_DIR / "uploads"
STATIC_DIR = Path(__file__).resolve().parent / "static"
SESSION_COOKIE = "job_agent_session"
SESSION_MAX_AGE_SECONDS = int(os.getenv("JOB_AGENT_SESSION_MAX_AGE_SECONDS", str(60 * 60 * 12)))
OTP_TTL_MINUTES = int(os.getenv("JOB_AGENT_OTP_TTL_MINUTES", "10"))
APP_SECRET = os.getenv("JOB_AGENT_SECRET_KEY", "local-dev-change-me")
COOKIE_SECURE = os.getenv("JOB_AGENT_COOKIE_SECURE", "false").lower() == "true"
DEV_RETURN_OTP = os.getenv("JOB_AGENT_DEV_RETURN_OTP", "true").lower() == "true"
EMAIL_PROVIDER = os.getenv("JOB_AGENT_EMAIL_PROVIDER", "smtp").strip().lower()
SES_REGION = os.getenv("JOB_AGENT_SES_REGION", os.getenv("AWS_REGION", "ap-south-1"))
AZURE_SPEECH_KEY = os.getenv("JOB_AGENT_AZURE_SPEECH_KEY", "").strip()
AZURE_SPEECH_REGION = os.getenv("JOB_AGENT_AZURE_SPEECH_REGION", "").strip()
EMAIL_PATTERN = re.compile(
    r"^(?=.{6,254}$)(?!.*\.\.)[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,63}$",
    re.IGNORECASE,
)
if COOKIE_SECURE and APP_SECRET == "local-dev-change-me":
    raise RuntimeError("Set JOB_AGENT_SECRET_KEY to a long random value before running with secure cookies.")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
init_db()

DOCUMENT_WORKERS = max(1, int(os.getenv("JOB_AGENT_DOCUMENT_WORKERS", "2")))
DOCUMENT_EXECUTOR = ThreadPoolExecutor(max_workers=DOCUMENT_WORKERS, thread_name_prefix="resume-render")
_document_tasks: set[str] = set()
_document_tasks_lock = threading.Lock()
_interview_start_lock = threading.Lock()
_mock_test_start_lock = threading.Lock()


class DailyScheduler:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self.last_result: dict | None = None
        self.last_run_at: str | None = None
        self.last_error: str | None = None
        self.created_at: str | None = None
        self.next_run_at: str | None = None
        self.daily_at: str | None = None
        self.timezone_name: str = SCHEDULE_TIMEZONE
        self.resume_path: str | None = None
        self.resume_uri: str = ""
        self.config: AppConfig | None = None
        self.user_email: str | None = None
        self.history: list[dict] = []
        self._externally_active = False

    def start(
        self,
        resume_path: str,
        config: AppConfig,
        daily_at: str,
        user_email: str,
        timezone_name: str = SCHEDULE_TIMEZONE,
        resume_uri: str = "",
        persist: bool = True,
    ) -> None:
        hour, minute = _parse_hhmm(daily_at)
        zone = _timezone(timezone_name)
        with self._lock:
            self.stop()
            self._stop_event = threading.Event()
            self.resume_path = resume_path
            self.resume_uri = resume_uri
            self.config = config
            self.user_email = normalize_email(user_email)
            self.daily_at = daily_at
            self.timezone_name = zone.key
            self.created_at = datetime.now().isoformat(timespec="seconds")
            self.last_result = None
            self.last_run_at = None
            self.last_error = None
            self.next_run_at = _next_run_time(hour, minute, zone).isoformat(timespec="minutes")
            if persist:
                save_schedule(
                    self.user_email,
                    daily_at=daily_at,
                    timezone_name=self.timezone_name,
                    resume_path=resume_path,
                    resume_uri=resume_uri,
                    config_payload=_config_payload(config),
                    next_run_at=self.next_run_at,
                )
                if uses_eventbridge_scheduler():
                    upsert_user_schedule(self.user_email, daily_at, self.timezone_name)
            if uses_eventbridge_scheduler():
                self._externally_active = True
                return
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def stop(self) -> None:
        if self._thread and self._thread.is_alive():
            self._stop_event.set()
            self._thread.join(timeout=1)
        self._thread = None
        self._externally_active = False
        self.next_run_at = None
        self.timezone_name = SCHEDULE_TIMEZONE

    @property
    def is_running(self) -> bool:
        return bool(
            (self._thread and self._thread.is_alive())
            or self._externally_active
        )

    def snapshot(self) -> dict:
        return {
            "running": self.is_running,
            "daily_at": self.daily_at,
            "timezone": self.timezone_name,
            "next_run_at": self.next_run_at,
            "created_at": self.created_at,
            "last_run_at": self.last_run_at,
            "last_error": self.last_error,
            "resume_path": self.resume_path,
            "last_result": self.last_result,
            "history": self.history[-1:],
        }

    def _loop(self) -> None:
        assert self.config is not None
        assert self.resume_path is not None
        assert self.daily_at is not None
        assert self.user_email is not None
        hour, minute = _parse_hhmm(self.daily_at)
        zone = _timezone(self.timezone_name)
        while not self._stop_event.is_set():
            next_run = _next_run_time(hour, minute, zone)
            self.next_run_at = next_run.isoformat(timespec="minutes")
            update_schedule_status(self.user_email, next_run_at=self.next_run_at)
            wait_seconds = max(1, (next_run - datetime.now(zone)).total_seconds())
            if self._stop_event.wait(wait_seconds):
                return
            started_at = datetime.now().isoformat(timespec="seconds")
            try:
                resume_path = self._resolved_resume_path()
                self.last_result = run_agent(resume_path, self.config, trigger="scheduled", user_email=self.user_email)
                self.last_run_at = self.last_result["generated_at"]
                self.last_error = None
                self.history.append(_history_item("scheduled", started_at, self.last_result))
                update_schedule_status(
                    self.user_email,
                    last_run_at=self.last_run_at,
                    last_error="",
                    last_result=self.last_result,
                )
            except Exception as exc:
                self.last_error = str(exc)
                self.history.append(
                    {
                        "trigger": "scheduled",
                        "started_at": started_at,
                        "finished_at": datetime.now().isoformat(timespec="seconds"),
                        "status": "failed",
                        "error": str(exc),
                    }
                )
                update_schedule_status(self.user_email, last_error=str(exc))

    def _resolved_resume_path(self) -> str:
        assert self.resume_path is not None
        path = Path(self.resume_path)
        if path.exists():
            return str(path)
        if self.resume_uri:
            assert self.user_email is not None
            restored = download_file(self.resume_uri, _user_upload_dir(self.user_email))
            self.resume_path = str(restored)
            return str(restored)
        return str(path)


class SchedulerRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._schedulers: dict[str, DailyScheduler] = {}

    def get(self, user_email: str) -> DailyScheduler | None:
        with self._lock:
            return self._schedulers.get(normalize_email(user_email))

    def get_or_create(self, user_email: str) -> DailyScheduler:
        normalized = normalize_email(user_email)
        with self._lock:
            return self._schedulers.setdefault(normalized, DailyScheduler())

    def stop(self, user_email: str) -> dict:
        scheduler = self.get(user_email)
        if not scheduler:
            return _empty_scheduler_snapshot()
        scheduler.stop()
        return scheduler.snapshot()

    def stop_all(self) -> None:
        with self._lock:
            schedulers = list(self._schedulers.values())
        for scheduler in schedulers:
            scheduler.stop()


schedulers = SchedulerRegistry()


def start_background_guards() -> None:
    """Send approved emails after their undo window; purge expired accounts daily."""
    approvals.SENDER.start()
    threading.Thread(target=privacy.RETENTION.maybe_run, name="retention", daemon=True).start()


@app.on_event("startup")
def restore_active_schedule() -> None:
    start_background_guards()
    for saved in active_schedules(limit=1000):
        try:
            scheduler = schedulers.get_or_create(saved["user_email"])
            scheduler.start(
                saved["resume_path"],
                _config_from_payload(saved["config_payload"]),
                saved["daily_at"],
                saved["user_email"],
                timezone_name=saved.get("timezone") or SCHEDULE_TIMEZONE,
                resume_uri=saved.get("resume_uri") or "",
                persist=False,
            )
            scheduler.last_run_at = saved.get("last_run_at")
            scheduler.last_error = saved.get("last_error")
            scheduler.last_result = saved.get("last_result")
            if scheduler.last_result:
                scheduler.history.append(_history_item("scheduled", scheduler.last_run_at or "", scheduler.last_result))
        except Exception as exc:
            update_schedule_status(saved["user_email"], last_error=f"Schedule restore failed: {exc}")


def _empty_scheduler_snapshot() -> dict:
    return {
        "running": False,
        "daily_at": None,
        "timezone": SCHEDULE_TIMEZONE,
        "next_run_at": None,
        "created_at": None,
        "last_run_at": None,
        "last_error": None,
        "resume_path": None,
        "last_result": None,
        "history": [],
    }


def current_user_email(session_cookie: str | None) -> str | None:
    if not session_cookie:
        return None
    try:
        payload_b64, signature = session_cookie.split(".", 1)
        expected = hmac.new(APP_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(_pad_b64(payload_b64)).decode("utf-8"))
    except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    issued_at = int(payload.get("iat", 0))
    if issued_at + SESSION_MAX_AGE_SECONDS < int(time.time()):
        return None
    email = payload.get("email") if isinstance(payload, dict) else None
    if email and not access.may_sign_in(str(email)):
        # Access was removed (or the portal was switched back to Kairoz only): signed out.
        return None
    return normalize_email(email) if email else None


def require_user(session_cookie: str | None) -> str:
    user_email = current_user_email(session_cookie)
    if not user_email:
        raise HTTPException(status_code=401, detail="Sign in required.")
    return user_email


def _hash_otp(email: str, otp: str) -> str:
    return hmac.new(APP_SECRET.encode("utf-8"), f"{normalize_email(email)}:{otp}".encode("utf-8"), hashlib.sha256).hexdigest()


def _validated_email(email: str) -> str:
    normalized = normalize_email(email)
    local_part = normalized.split("@", 1)[0] if "@" in normalized else ""
    if (
        not EMAIL_PATTERN.fullmatch(normalized)
        or len(local_part) > 64
        or local_part.startswith(".")
        or local_part.endswith(".")
        or any(char.isspace() for char in normalized)
    ):
        raise HTTPException(status_code=400, detail="Enter a valid email address like name@example.com.")
    return normalized


def _contact_email(email: str, user_email: str) -> str:
    """Email shown on the resume and recruiter emails.

    Defaults to the sign-in email; a different address typed in the form (or
    filled from the resume) is used when it is valid. Storage, quotas and
    sessions always stay keyed by the sign-in email.
    """
    value = (email or "").strip()
    return _validated_email(value) if value else normalize_email(user_email)


def _session_token(email: str) -> str:
    payload = json.dumps({"email": normalize_email(email), "iat": int(time.time())}, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(APP_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{signature}"


def _pad_b64(value: str) -> bytes:
    return (value + "=" * (-len(value) % 4)).encode("ascii")


def _send_otp_email(email: str, otp: str) -> bool:
    if EMAIL_PROVIDER == "ses":
        return _send_otp_email_ses(email, otp)
    smtp_host = os.getenv("JOB_AGENT_SMTP_HOST", "")
    smtp_user = os.getenv("JOB_AGENT_SMTP_USERNAME", "")
    smtp_password = os.getenv("JOB_AGENT_SMTP_PASSWORD", "")
    from_email = os.getenv("JOB_AGENT_SMTP_FROM", smtp_user)
    if not all((smtp_host, smtp_user, smtp_password, from_email)):
        # Never write sign-in codes to production logs.
        if DEV_RETURN_OTP:
            print(f"[job-agent] OTP for {email}: {otp}")
        return False
    message = EmailMessage()
    message["Subject"] = "Your Job Hunting Agent sign-in code"
    message["From"] = from_email
    message["To"] = email
    message.set_content(f"Your Job Hunting Agent OTP is {otp}. It expires in {OTP_TTL_MINUTES} minutes.")
    with smtplib.SMTP(smtp_host, int(os.getenv("JOB_AGENT_SMTP_PORT", "587"))) as smtp:
        smtp.starttls()
        smtp.login(smtp_user, smtp_password)
        smtp.send_message(message)
    return True


def _send_otp_email_ses(email: str, otp: str) -> bool:
    from_email = os.getenv("JOB_AGENT_SES_FROM", os.getenv("JOB_AGENT_SMTP_FROM", "")).strip()
    if not from_email:
        print("[job-agent] SES OTP delivery is not configured." + (f" OTP for {email}: {otp}" if DEV_RETURN_OTP else ""))
        return False

    subject = "Your Job Hunting Agent sign-in code"
    body = (
        f"Your Job Hunting Agent OTP is {otp}.\n\n"
        f"It expires in {OTP_TTL_MINUTES} minutes. If you did not request this code, you can ignore this email."
    )
    try:
        client = _ses_client()
        client.send_email(
            FromEmailAddress=from_email,
            Destination={"ToAddresses": [email]},
            Content={
                "Simple": {
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
                }
            },
        )
    except Exception as exc:
        print(f"[job-agent] SES OTP delivery failed for {email}: {exc}")
        return False
    return True


def _ses_sender_configured() -> bool:
    return bool(os.getenv("JOB_AGENT_SES_FROM", os.getenv("JOB_AGENT_SMTP_FROM", "")).strip())


def _ses_email_status(email: str) -> str:
    try:
        response = _ses_client().get_email_identity(EmailIdentity=normalize_email(email))
        status = str(response.get("VerificationStatus") or "NOT_STARTED")
    except Exception as exc:
        print(f"[job-agent] SES verification status check failed for {email}: {exc}")
        status = "UNKNOWN"
    save_email_verification(email, status, detail="SES identity status checked.")
    return status


def _ses_email_verified(email: str) -> bool:
    if _ses_email_status(email).upper() == "SUCCESS":
        ensure_user(normalize_email(email))
        return True
    return False


def _start_ses_email_verification(email: str) -> dict:
    normalized = normalize_email(email)
    if EMAIL_PROVIDER != "ses":
        save_email_verification(normalized, "SUCCESS", detail="Non-SES local provider; verification bypassed for local/dev mode.")
        ensure_user(normalized)
        return {"status": "verified", "email": normalized, "provider": EMAIL_PROVIDER}
    try:
        _ses_client().create_email_identity(EmailIdentity=normalized)
        save_email_verification(normalized, "PENDING", detail="AWS SES verification email requested.")
    except Exception as exc:
        status = _ses_email_status(normalized)
        if status.upper() == "SUCCESS":
            ensure_user(normalized)
            return {"status": "verified", "email": normalized, "provider": "ses"}
        save_email_verification(normalized, status, detail=f"SES verification request did not complete: {exc}")
        if status.upper() in {"PENDING", "TEMPORARY_FAILURE"}:
            return {"status": "pending", "email": normalized, "provider": "ses", "ses_status": status}
        raise HTTPException(status_code=503, detail="We couldn't send the verification email right now. Please try again in a few minutes.") from exc
    return {"status": "pending", "email": normalized, "provider": "ses", "ses_status": "PENDING"}


def _ses_client():
    import boto3

    return boto3.client("sesv2", region_name=SES_REGION)


def _localized(html: str, lang: str | None) -> HTMLResponse:
    """Render a page in the language chosen in the picker (cookie ``jha_lang``)."""
    from .pages import localize_document

    response = HTMLResponse(localize_document(html, lang or ""))
    from .pages import normalize_lang

    response.headers["Content-Language"] = normalize_lang(lang)
    response.headers["Vary"] = "Cookie"
    return response


@app.get("/", response_class=HTMLResponse)
def index(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/login", status_code=303)
    return _localized(_page(user_email, _profile_for_user(user_email)), jha_lang)


@app.get("/mock-interview", response_class=HTMLResponse)
def mock_interview_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/login", status_code=303)
    return _localized(_studio_palette(_mock_interview_page(user_email)), jha_lang)


@app.get("/mock-test", response_class=HTMLResponse)
def mock_test_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/login", status_code=303)
    return _localized(_mock_test_page(user_email), jha_lang)


@app.get("/login", response_class=HTMLResponse)
def login_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    if current_user_email(job_agent_session):
        return RedirectResponse("/", status_code=303)
    return _localized(_login_page(), jha_lang)


@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    """Kairoz admins' own sign-in: only admin emails get a code, and it opens the Access page afterwards."""
    user_email = current_user_email(job_agent_session)
    if user_email:
        return RedirectResponse("/admin/access" if access.is_admin(user_email) else "/", status_code=303)
    return _localized(_login_page(kind="admin"), jha_lang)


@app.get("/institution/login", response_class=HTMLResponse)
def placement_login_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    """The placement team's own sign-in: same code by email, its own look, and it opens Placement team afterwards."""
    if current_user_email(job_agent_session):
        return RedirectResponse("/institution", status_code=303)
    return _localized(_login_page(kind="placement"), jha_lang)


# ------------------------------------------------------------ access requests and the details form
@app.get("/request-access", response_class=HTMLResponse)
def request_access_page(jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    return _localized(_request_access_page(), jha_lang)


@app.post("/api/access/request")
def create_access_request(request: Request, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()]) -> dict:
    """Someone without access asks for it (no sign-in needed: they cannot sign in yet)."""
    normalized = _validated_email(str(payload.get("email") or ""))
    enforce_limit("register_ip", _client_ip(request))
    if access.may_sign_in(normalized):
        return {"status": "allowed", "message": "This email can already sign in. Go back to sign in and request your code."}
    try:
        item = access.create_request(normalized, name=str(payload.get("name") or ""), role=str(payload.get("role") or ""),
                                     mobile=str(payload.get("mobile") or ""), organisation=str(payload.get("organisation") or ""),
                                     message=str(payload.get("message") or ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ops_db.audit(normalized, "access_requested", detail={"role": item.get("role"), "organisation": item.get("organisation")})
    if not item.get("updated"):
        background_tasks.add_task(_notify_kairoz, "Job Hunting Agent: new access request",
                                  f"{item.get('name')} ({normalized}, {item.get('organisation')}) asked for access.\n"
                                  "Approve or reject it on the Access page in the admin area.")
    return {"status": "requested", "message": "Request sent. Kairoz will email you when it is approved."}


@app.get("/welcome", response_class=HTMLResponse)
def welcome_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/login", status_code=303)
    if access.is_staff(user_email):
        return RedirectResponse("/", status_code=303)
    return _localized(_welcome_page(user_email), jha_lang)


@app.get("/api/details")
def get_details(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    saved = access.details_for(user_email)
    keep = access.DETAIL_COLUMNS
    return {"details": {key: saved.get(key) or "" for key in keep} if saved else None,
            "required": access.needs_details(user_email)}


@app.post("/api/details")
def save_details(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    first_time = access.details_for(user_email) is None
    try:
        details = access.clean_details(str(payload.get("role") or ""), payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    access.save_details(user_email, details)
    if not account_name(user_email):
        set_account_name(user_email, details["name"])  # also the name used in greetings
    ops_db.audit(user_email, "details_saved" if first_time else "details_updated", detail={"role": details["role"]})
    from . import institution_db

    if details["role"] == "placement" and _set_up_listed_college(user_email, details["institution"]):
        return {"status": "saved", "next": "/institution"}
    if first_time and institution_db.admin_institutions(user_email):
        return {"status": "saved", "next": "/institution"}   # a placement team goes straight to its page
    return {"status": "saved", "next": "/#run" if first_time else "/privacy"}


def _set_up_listed_college(email: str, institution_name: str) -> bool:
    """A placement email Kairoz listed gets its college on the first details save: a new college makes
    them its head, an existing one (same name) adds them as placement staff. Once they have any place in a
    college (even one they were switched off from) nothing is changed again."""
    from . import campus_db, db, institution_db

    normalized = db.normalize_email(email)
    if normalized not in access.placement_emails() or access.is_admin(normalized):
        return False

    with db.connection() as conn:
        if ops_db._one(conn, "SELECT id FROM institution_members WHERE user_email = ? AND role = 'admin'", (normalized,)):
            return False
        same = ops_db._one(conn, "SELECT id FROM institutions WHERE LOWER(TRIM(name)) = ? ORDER BY id LIMIT 1",
                           (" ".join(institution_name.split()).lower(),))
    if same:
        try:
            campus_db.set_staff(int(same["id"]), normalized, "staff", 0, by="placement_email_list")
        except ValueError:   # already a student of that college
            return False
        institution_id = int(same["id"])
    else:
        institution_id = institution_db.create_institution(institution_name, "placement_email_list", [normalized])
        campus_db.set_staff(institution_id, normalized, "head", 0, by="placement_email_list")
    access.forget(normalized)
    ops_db.audit(normalized, "college_set_up_from_list", detail={"institution_id": institution_id, "joined_existing": bool(same)})
    return True


# ------------------------------------------------------------ admin: Access and People
@app.get("/admin/access", response_class=HTMLResponse)
def admin_access_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/admin/login", status_code=303)
    if not access.is_admin(user_email):
        raise HTTPException(status_code=403, detail="Admin access required.")
    from .access_pages import access_page

    return _localized(access_page(user_email), jha_lang)


@app.get("/api/admin/access")
def admin_access(requests: str = "pending", q: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    require_admin(job_agent_session)
    status = requests if requests in access.REQUEST_STATUSES else "pending"
    return {"mode": access.mode_details(), "status": status, "requests": access.requests(status, q), "counts": access.request_counts(),
            "grants": [item for item in access.grants() if item["kind"] != "block"],
            "removed": [item for item in access.grants() if item["kind"] == "block"],
            "existing_accounts": access.existing_accounts(), "admin_domains": sorted(access.admin_domains()),
            "admin_emails": sorted(access._csv("JOB_AGENT_ADMIN_EMAILS")), "trusted_emails": sorted(access._csv("JOB_AGENT_TRUSTED_EMAILS")),
            "placement_emails": sorted(access.placement_emails()), "direct_emails": sorted(access.direct_emails())}


@app.post("/api/admin/access/mode")
def admin_access_mode(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """The one switch: Kairoz only <-> open to everyone."""
    user_email = require_admin(job_agent_session)
    try:
        mode = access.set_access_mode(str(payload.get("mode") or ""), user_email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ops_db.audit(user_email, "access_mode_changed", detail={"mode": mode})
    metrics.emit("access_mode_changed", user_email=user_email, mode=mode)
    return access.mode_details()


@app.post("/api/admin/access/grants")
def admin_add_grant(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_admin(job_agent_session)
    kind = str(payload.get("kind") or "")
    try:
        value = _validated_email(str(payload.get("value") or "")) if kind == "email" else str(payload.get("value") or "")
        item = access.grant(kind, value, user_email, note=str(payload.get("note") or ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ops_db.audit(user_email, "access_granted", detail={"kind": kind, "value": item.get("value")})
    return item


@app.delete("/api/admin/access/grants/{grant_id}")
def admin_remove_grant(grant_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_admin(job_agent_session)
    item = access.revoke(grant_id, by=user_email)
    if not item:
        raise HTTPException(status_code=404, detail="Not found.")
    ops_db.audit(user_email, "access_removed", detail={"kind": item.get("kind"), "value": item.get("value")})
    return {"status": "removed"}


@app.post("/api/admin/access/remove")
def admin_remove_access(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Take access away from one person, also someone who already has an account. Admins cannot be removed here."""
    user_email = require_admin(job_agent_session)
    email = _validated_email(str(payload.get("email") or ""))
    if access.is_staff(email):
        raise HTTPException(status_code=400, detail="Admins and always-allowed emails are set in the app settings, not here.")
    note = " ".join(str(payload.get("note") or "").split())[:200]
    access.block(email, user_email, note or "Removed by an admin")
    ops_db.audit(email, "access_removed", actor=user_email, detail={"note": note})
    return {"status": "removed"}


@app.post("/api/admin/access/allow")
def admin_allow_email(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_admin(job_agent_session)
    email = _validated_email(str(payload.get("email") or ""))
    if not access.allow_email(email):
        raise HTTPException(status_code=404, detail="This person's access was not removed.")
    ops_db.audit(email, "access_allowed_again", actor=user_email)
    return {"status": "allowed"}


@app.delete("/api/admin/access/removed/{block_id}")
def admin_allow_again(block_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_admin(job_agent_session)
    item = access.allow_again(block_id)
    if not item:
        raise HTTPException(status_code=404, detail="Not found.")
    ops_db.audit(item["value"], "access_allowed_again", actor=user_email)
    return {"status": "allowed"}


@app.post("/api/admin/access/requests/{request_id}/{decision}")
def admin_decide_access(request_id: int, decision: str, background_tasks: BackgroundTasks, payload: Annotated[dict | None, Body()] = None,
                        job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Approve or reject from any list (an admin can change their mind); every step goes into the request's history."""
    user_email = require_admin(job_agent_session)
    if decision not in {"approve", "reject"}:
        raise HTTPException(status_code=404, detail="Not found.")
    note = " ".join(str((payload or {}).get("note") or "").split())[:300]
    item = access.decide_request(request_id, approve=decision == "approve", by=user_email, note=note)
    if not item:
        raise HTTPException(status_code=409, detail="This request is already in that list. Refresh the page.")
    ops_db.audit(item["user_email"], f"access_request_{item['status']}", actor=user_email,
                 detail={"request_id": request_id, "from": item["previous_status"], "note": note})
    emailed = False
    if decision == "approve":
        emailed = _email_configured()
        body = ("Your access to Job Hunting Agent by Kairoz Corporation is approved.\n\n"
                "Sign in with this email; we will send you a 6-digit code. The first time, you fill in a few details about you.")
        background_tasks.add_task(_send_notice_email, item["user_email"], "Your Job Hunting Agent access is approved", body)
    elif item["previous_status"] == "pending":
        emailed = _email_configured()
        body = "Thank you for your interest in Job Hunting Agent. We cannot give you access at the moment."
        background_tasks.add_task(_send_notice_email, item["user_email"], "Your Job Hunting Agent access request", body)
    return {"status": item["status"], "previous_status": item["previous_status"], "emailed": emailed, "counts": access.request_counts()}


@app.get("/api/admin/access/requests/{request_id}/history")
def admin_access_history(request_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    require_admin(job_agent_session)
    return {"history": access.request_history(request_id)}


@app.get("/api/admin/access/requests.xlsx")
def admin_access_requests_xlsx(status: str = "pending", q: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> Response:
    from datetime import datetime

    from .xlsx_writer import workbook

    user_email = require_admin(job_agent_session)
    status = status if status in access.REQUEST_STATUSES else "pending"
    stamp = lambda ts: datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M") if ts else ""
    roles = {"student": "Student", "teacher": "Teacher", "placement": "Placement staff"}
    rows = access.requests(status, q, limit=5000)
    head = ["Request", "Status", "Name", "Email", "Role", "Mobile", "College / institution", "Message", "Requested",
            "Decided by", "Decided", "Reason"]
    data = [[row["id"], row["status"].title(), row["name"], row["user_email"], roles.get(row["role"], row["role"]), row["mobile"],
             row["organisation"], row["message"], stamp(row["created_at"]), row.get("decided_by") or "", stamp(row.get("decided_at")),
             row.get("decision_note") or ""] for row in rows]
    content = workbook([(status.title(), [head, *data])])
    ops_db.audit(user_email, "access_requests_exported", detail={"status": status, "rows": len(rows)})
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="access-requests-{status}.xlsx"', "Cache-Control": "no-store"})


@app.get("/admin/people", response_class=HTMLResponse)
def admin_people_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/admin/login", status_code=303)
    if not access.is_admin(user_email):
        raise HTTPException(status_code=403, detail="Admin access required.")
    from .access_pages import people_page

    return _localized(people_page(user_email), jha_lang)


def _people(role: str, q: str) -> list[dict]:
    rows = access.people("" if role in {"", "missing"} else role, q[:80])
    return [row for row in rows if not row["details_filled"] and row["role"] != "staff"] if role == "missing" else rows


@app.get("/api/admin/people")
def admin_people(role: str = "", q: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_admin(job_agent_session)
    rows = _people(role, q)
    ops_db.audit(user_email, "people_viewed", detail={"rows": len(rows)})
    return {"people": rows}


@app.get("/api/admin/people.xlsx")
def admin_people_xlsx(role: str = "", q: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> Response:
    from .xlsx_writer import workbook

    user_email = require_admin(job_agent_session)
    rows = _people(role, q)
    head = ["Name", "Email", "Role", "Mobile", "Course", "Batch", "Specialisation", "CGPA", "Speciality / subject",
            "Department", "Experience (years)", "Institution", "Access", "Joined", "Last sign-in"]
    keys = ["name", "email", "role", "mobile", "course", "batch", "specialisation", "cgpa", "subject", "department",
            "experience_years", "institution", "access", "created_at", "last_login_at"]
    roles = {"student": "Student", "teacher": "Teacher", "placement": "Placement staff", "staff": "Kairoz staff", "": "Not filled"}
    cells = lambda row: [roles.get(row.get(key, ""), row.get(key, "")) if key == "role" else row.get(key, "") for key in keys]
    content = workbook([("People", [head, *[cells(row) for row in rows]])])
    ops_db.audit(user_email, "people_exported", detail={"rows": len(rows)})
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="job-hunting-agent-people.xlsx"', "Cache-Control": "no-store"})


@app.get("/register", response_class=HTMLResponse)
def register_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    if current_user_email(job_agent_session):
        return RedirectResponse("/", status_code=303)
    return _localized(_register_page(), jha_lang)


ACCESS_REQUIRED = "Job Hunting Agent is open by approval for now. Request access and we will email you when it is approved."


def _access_required(email: str) -> JSONResponse:
    """The answer for an email that may not sign in yet: no code is created or sent."""
    metrics.emit("login_blocked_access", user_email=email)
    return JSONResponse({"detail": ACCESS_REQUIRED, "access": "request", "email": email}, status_code=403)


@app.post("/api/auth/request-otp")
def request_otp(request: Request, email: Annotated[str, Form()] = "", kind: Annotated[str, Form()] = ""):
    normalized = _validated_email(email)
    enforce_limit("otp_request_ip", _client_ip(request))
    if kind == "admin" and not access.is_admin(normalized):   # the admin sign-in sends codes to admins only
        return JSONResponse({"detail": "This sign-in is only for Kairoz admins. Use Student or teacher to sign in.", "email": normalized},
                            status_code=403)
    if not access.may_sign_in(normalized):
        return _access_required(normalized)
    enforce_limit("otp_request_email", normalized)
    if EMAIL_PROVIDER == "ses" and not DEV_RETURN_OTP:
        if not _ses_sender_configured():
            raise HTTPException(status_code=503, detail="We couldn't send your sign-in code right now. Please try again in a few minutes.")
        if not _ses_email_verified(normalized):
            raise HTTPException(
                status_code=403,
                detail="This email isn't verified yet. Create an account first, open the link in the verification email, then request your sign-in code here.",
            )
    otp = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_TTL_MINUTES)
    save_otp(normalized, _hash_otp(normalized, otp), expires_at)
    sent = _send_otp_email(normalized, otp)
    metrics.emit("otp_requested", user_email=normalized, delivered=bool(sent))
    if not sent and not DEV_RETURN_OTP:
        raise HTTPException(status_code=503, detail="We couldn't send your sign-in code right now. Please try again in a few minutes.")
    response = {
        "status": "sent",
        "email": normalized,
        "delivery": "email" if sent else "server-log",
        "expires_in_minutes": OTP_TTL_MINUTES,
    }
    if DEV_RETURN_OTP and not sent:
        response["dev_otp"] = otp
    return response


@app.post("/api/auth/register-email")
def register_email(request: Request, email: Annotated[str, Form()] = "", name: Annotated[str, Form()] = ""):
    normalized = _validated_email(email)
    enforce_limit("register_ip", _client_ip(request))
    if not access.may_sign_in(normalized):
        return _access_required(normalized)
    if name.strip():
        try:
            set_account_name(normalized, name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    current = email_verification(normalized)
    status = (current or {}).get("status", "")
    if status.upper() == "SUCCESS" or (EMAIL_PROVIDER == "ses" and _ses_email_verified(normalized)):
        ensure_user(normalized)
        return {"status": "verified", "email": normalized, "message": "This email is already verified. Go back to login and request your sign-in code."}
    result = _start_ses_email_verification(normalized)
    result["message"] = (
        "Verification link sent. Open the email, click the link, "
        "then go back to login and request your sign-in code."
    )
    return result


@app.post("/api/auth/verify")
def verify_otp(request: Request, email: Annotated[str, Form()] = "", otp: Annotated[str, Form()] = "", next: Annotated[str, Form()] = ""):
    normalized = _validated_email(email)
    enforce_limit("otp_verify_ip", _client_ip(request))
    if not access.may_sign_in(normalized):
        return _access_required(normalized)
    outcome = ops_db.verify_otp(normalized, _hash_otp(normalized, otp.strip()), compare=hmac.compare_digest)
    if outcome != "ok":
        metrics.emit("otp_locked" if outcome == "locked" else "login_failed", user_email=normalized, outcome=outcome)
        if outcome == "locked":
            raise HTTPException(status_code=429, detail="Too many wrong codes. This code is now blocked; request a new OTP.")
        raise HTTPException(status_code=400, detail="Invalid or expired OTP.")
    metrics.emit("login_ok", user_email=normalized)
    next_page = request.cookies.get("jha_next", "")
    target = next_page if next_page in NEXT_PAGES else "/"
    if next == "/admin/access":   # signed in from the admin sign-in
        target = "/admin/access" if access.is_admin(normalized) else "/"
    if next == "/institution":   # signed in from the placement team sign-in
        from . import institution_db

        target = "/institution" if institution_db.admin_institutions(normalized) or access.is_admin(normalized) else "/"
    if access.needs_details(normalized):
        target = "/welcome"
    response = RedirectResponse(target, status_code=303)
    if next_page:
        response.delete_cookie("jha_next")
    response.set_cookie(
        SESSION_COOKIE,
        _session_token(normalized),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
    )
    return response


@app.post("/api/auth/logout")
def logout(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> RedirectResponse:
    user_email = current_user_email(job_agent_session)
    if user_email:
        # The next sign-in starts with an empty Run & profile form and workspace.
        # Earlier runs stay in Run history; the daily schedule keeps its own copy.
        start_new_search(user_email)
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE)
    # Signing out also clears what this site kept in the browser (saved mock-test
    # answers, cached pages), so the next person on a shared computer starts clean.
    # The account and its saved data on the server are untouched.
    response.headers["Clear-Site-Data"] = '"cache", "storage"'
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/health/ready")
def health_ready() -> JSONResponse:
    """Readiness for the load balancer: the database must answer."""
    from .db import connection

    try:
        with connection() as conn:
            conn.execute("SELECT 1")
    except Exception as exc:
        return JSONResponse({"status": "unavailable", "database": type(exc).__name__}, status_code=503)
    return JSONResponse({"status": "ok", "database": "ok", "outbox_sender": approvals.SENDER._thread is not None})


@app.get("/api/dashboard")
def dashboard(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    pinned = active_run_id(user_email)
    shown = _active_run(user_email)
    latest_run = _run_with_payload_id(shown) if shown else None
    scheduler = schedulers.get(user_email)
    scheduler_snapshot = scheduler.snapshot() if scheduler else _persisted_scheduler_snapshot(user_email)
    scheduler_snapshot["history"] = [_run_history_item(latest_run)] if latest_run else []
    scheduler_snapshot["profile"] = _schedule_profile(user_email)
    if pinned is not None:
        # The workspace shows the chosen run only; daily results are listed in Run history.
        scheduler_snapshot["last_result"] = None
    profile = _profile_for_user(user_email)
    return {
        "profile": profile,
        "account_name": account_name(user_email),
        "latest_run": latest_run,
        "workspace": "new" if pinned == 0 else "run" if latest_run else "empty",
        "run_count": count_runs(user_email),
        "shown_profile": run_profile_summary((shown or {}).get("payload") or {}) if shown else None,
        "newer_daily_run": _newer_daily_run(user_email, shown) if pinned is not None else None,
        "scheduler": scheduler_snapshot,
        "portal_search_links": portal_search_links(
            _split_csv(profile.get("target_roles", "")), _split_csv(profile.get("locations", "")),
            float(profile.get("experience_years") or 0),
        ),
        "has_consent": privacy.has_consent(user_email),
    }


@app.get("/api/account/name")
def read_account_name(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    return {"account_name": account_name(user_email), "email": user_email}


@app.post("/api/account/name")
def update_account_name(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    """The name shown in the greeting. It belongs to the account, not to any resume."""
    user_email = require_user(job_agent_session)
    try:
        name = set_account_name(user_email, str(payload.get("name") or ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"account_name": name}


@app.get("/api/runs")
def runs(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    shown = _active_run(user_email)
    return {"runs": [_run_with_payload_id(shown)] if shown else []}


# ------------------------------------------------------------ workspace and run history
# The dashboard shows one run at a time (users.active_run_id). "New search" empties the
# Run & profile form and the workspace; every run stays in Run history with a copy of the
# profile and resume it used, so it can be opened again or its details reused.

def start_new_search(user_email: str) -> None:
    clear_user_profile(user_email)
    set_active_run(user_email, 0)


def _active_run(user_email: str) -> dict | None:
    """The run the workspace shows: the chosen one, none after New search, else the latest."""
    pinned = active_run_id(user_email)
    if pinned == 0:
        return None
    if pinned is not None:
        return run_for_user(user_email, pinned)
    return next(iter(latest_runs(user_email, limit=1)), None)


def _schedule_profile(user_email: str) -> dict | None:
    """Whose profile the daily run uses (its own saved copy, not the form)."""
    saved = schedule_for_user(user_email)
    if not saved or not saved.get("active"):
        return None
    profile = (saved.get("config_payload") or {}).get("profile") or {}
    return {"name": str(profile.get("name") or ""), "target_roles": ", ".join(profile.get("target_roles") or ()),
            "resume_name": Path(str(saved.get("resume_path") or "")).name}


def _newer_daily_run(user_email: str, shown: dict | None) -> dict | None:
    """A daily run that finished after the run on screen, so the dashboard can point to it."""
    for item in run_history(user_email, limit=5):
        if shown and int(item["id"]) <= int(shown.get("id") or 0):
            return None
        if item.get("trigger") == "scheduled":
            summary = item.get("profile_summary") or {}
            return {"run_id": int(item["id"]), "generated_at": str(item.get("generated_at") or ""),
                    "job_count": int(item.get("job_count") or 0), "name": str(summary.get("name") or "")}
    return None


@app.post("/api/workspace/new")
def new_search(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Empty the Run & profile form and the workspace, to run someone else's resume."""
    user_email = require_user(job_agent_session)
    start_new_search(user_email)
    metrics.emit("workspace_new_search", user_email=user_email)
    return {"status": "new"}


@app.get("/api/history")
def history(
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user_email = require_user(job_agent_session)
    shown = _active_run(user_email)
    items = [
        {"run_id": int(item["id"]), "trigger": item.get("trigger") or "manual", "generated_at": str(item.get("generated_at") or ""),
         "ats_score": int(item.get("ats_score") or 0), "job_count": int(item.get("job_count") or 0),
         "profile": item.get("profile_summary") or {}}
        for item in run_history(user_email, limit=limit, offset=offset)
    ]
    return {"runs": items, "total": count_runs(user_email), "active_run_id": int(shown["id"]) if shown else 0,
            "schedule": _schedule_profile(user_email)}


@app.post("/api/history/{run_id}/open")
def open_history_run(run_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Show an earlier run on the dashboard (Overview, Job leads, Resume & ATS)."""
    user_email = require_user(job_agent_session)
    if not run_for_user(user_email, run_id):
        raise HTTPException(status_code=404, detail="Run not found.")
    set_active_run(user_email, run_id)
    return {"status": "opened", "run_id": run_id}


@app.post("/api/history/{run_id}/reuse")
def reuse_history_run(run_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Fill Run & profile with the details and resume an earlier run used, and show that run."""
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    search = (run.get("payload") or {}).get("_search_profile") or {}
    if not search.get("config") or not (search.get("resume_path") or search.get("resume_uri")):
        raise HTTPException(status_code=409, detail="This run is older than saved profiles. Open it, or fill in the details again.")
    save_user_profile(user_email, search["config"], resume_path=str(search.get("resume_path") or ""),
                      resume_uri=str(search.get("resume_uri") or ""), resume_name=str(search.get("resume_name") or ""))
    set_active_run(user_email, run_id)
    return {"status": "reused", "run_id": run_id}


@app.get("/api/runs/{run_id}")
def run_detail(
    run_id: int,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """One earlier run of the signed-in user, shaped like the latest run."""
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    return {"run": _run_with_payload_id(run)}


@app.get("/api/runs/{run_id}/jobs")
def paginated_run_jobs(
    run_id: int,
    cursor: Annotated[str, Query()] = "",
    limit: Annotated[int, Query(ge=1, le=25)] = DEFAULT_JOB_PAGE_SIZE,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    payload = run.get("payload") or {}
    try:
        page = paginate_jobs(
            list(payload.get("jobs") or []),
            run_id=run_id,
            secret=APP_SECRET,
            cursor=cursor,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"run_id": run_id, **page}


@app.get("/api/mock-interview/questions")
def mock_interview_questions(
    job_id: str = Query(default=""),
    run_id: int = Query(default=0),
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user_email = require_user(job_agent_session)
    profile = _profile_for_user(user_email)
    latest = _active_run(user_email)
    payload = (latest or {}).get("payload") or {}
    interview = _mock_interview_payload(profile, payload)
    job = _mock_test_job(user_email, job_id.strip(), run_id or None) if job_id.strip() else None
    if job_id.strip() and job is None:
        raise HTTPException(status_code=404, detail="Job lead not found in your recent runs.")
    if job is not None:
        interview = _job_interview_payload(job, interview)
    # The same job leads the Mock Test offers, so both features stay in step.
    interview["jobs"] = [_mock_test_job_summary(item, item_run_id) for item_run_id, item in _mock_test_candidate_jobs(user_email)]
    return interview


def _proctored_record(user_email: str, kind: str, assessment_id: int) -> dict:
    if kind == "mock_test":
        record = mock_test_record(user_email, assessment_id)
    elif kind == "mock_interview":
        record = mock_interview_session(user_email, assessment_id)
    else:
        raise HTTPException(status_code=400, detail="Unknown assessment type.")
    if not record:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    return record


@app.post("/api/proctor/heartbeat")
def proctor_heartbeat(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    kind, assessment_id = str(payload.get("kind") or ""), int(payload.get("assessment_id") or 0)
    _proctored_record(user_email, kind, assessment_id)
    result = proctor.heartbeat(user_email, kind, assessment_id)
    if not result:
        raise HTTPException(status_code=409, detail="This assessment was not started with monitoring.")
    return result


@app.post("/api/proctor/event")
def proctor_event(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    kind, assessment_id = str(payload.get("kind") or ""), int(payload.get("assessment_id") or 0)
    _proctored_record(user_email, kind, assessment_id)
    try:
        confidence = payload.get("confidence")
        result = proctor.report(user_email, kind, assessment_id,
            event_id=str(payload.get("event_id") or ""), signal=str(payload.get("signal") or ""),
            confidence=max(0.0, min(1.0, float(confidence))) if confidence is not None else None)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid monitoring event.") from exc
    if not result:
        raise HTTPException(status_code=409, detail="This assessment was not started with monitoring.")
    if result.get("action") in {"warning", "terminated"}:
        metrics.emit("assessment_proctor_event", user_email=user_email, kind=kind, signal=result["signal"], action=result["action"])
    return result


@app.post("/api/mock-interview/start")
def start_mock_interview(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user_email = require_user(job_agent_session)
    enforce_limit("mock_interview", user_email)
    profile = _profile_for_user(user_email)
    latest = _active_run(user_email)
    latest_payload = (latest or {}).get("payload") or {}
    interview = _mock_interview_payload(profile, latest_payload)
    job_id = str(payload.get("job_id") or "").strip()
    job = _mock_test_job(user_email, job_id, int(payload.get("run_id") or 0) or None) if job_id else None
    if job_id and job is None:
        raise HTTPException(status_code=404, detail="Job lead not found in your recent runs.")
    if job is not None:
        interview = _job_interview_payload(job, interview)
    region = str(payload.get("region") or "India")
    voice = _accent_for_region(region)
    accent = voice["label"]
    requested_limit = max(4, min(int(payload.get("question_limit") or 8), 12))
    interview_mode = str(payload.get("interview_mode") or _interview_mode_for_limit(requested_limit)).strip().lower()
    mode_limits = {"quick": 5, "standard": 8, "deep": 10}
    if interview_mode not in mode_limits:
        raise HTTPException(status_code=400, detail="Interview mode must be quick, standard, or deep.")
    if payload.get("proctor_ready") is not True:
        raise HTTPException(status_code=428, detail="Enable camera and microphone, pass the room check, and enter fullscreen before starting.")
    question_limit = mode_limits[interview_mode]
    # Keep history lookup and reservation together so two simultaneous starts in
    # this process cannot receive the same unseen set.
    with _interview_start_lock:
        # Weekly per-account quota: checked after the request is validated so a
        # rejected request never uses a slot, and inside the lock so two
        # simultaneous starts cannot both take the last one.
        quotas.check("mock_interview", user_email)
        history = mock_interview_question_history(user_email)
        if interview.get("job_fit_group"):
            questions = select_job_interview_sequence(
                interview["job_fit_group"], interview["groups"], question_limit, interview_mode, previous_questions=history,
            )
        else:
            questions = _interview_question_sequence(
                interview["groups"],
                question_limit,
                interview_mode,
                previous_questions=history,
            )
        # Technical roles: real coding problems at the candidate's level.
        questions = add_coding_questions(
            questions, roles=tuple(interview["roles"]), skills=tuple(interview["skills"]),
            level=str(interview.get("level") or "mid"), mode=interview_mode, previous_questions=history,
            seed=secrets.token_hex(8),
        )
        session_id = create_mock_interview_session(
            user_email,
            region=region,
            accent=accent,
            roles=tuple(interview["roles"]),
            skills=tuple(interview["skills"]),
            questions=questions,
            job_id=job_id if job else "",
            job_title=str((job or {}).get("title") or ""),
            company=str((job or {}).get("company") or ""),
        )
        proctor.start(user_email, "mock_interview", session_id)
    metrics.emit("mock_interview_started", user_email=user_email, job_specific=bool(job), mode=interview_mode,
                 coding_questions=sum(1 for item in questions if item.get("answer_mode") == "code"))
    return {
        "session_id": session_id,
        "region": region,
        "accent": accent,
        "voice": _accent_for_region(region),
        "tts_provider": "azure" if AZURE_SPEECH_KEY and AZURE_SPEECH_REGION else "browser",
        "interview_mode": interview_mode,
        "level": interview.get("level", "mid"),
        "roles": interview["roles"],
        "skills": interview["skills"],
        "job": interview.get("job"),
        "questions": questions,
        "usage": quotas.usage("mock_interview", user_email),
        "selection": {
            "new_questions": sum(not question["previously_asked"] for question in questions),
            "reused_questions": sum(question["previously_asked"] for question in questions),
            "history_questions_considered": len(history),
        },
    }


@app.post("/api/mock-interview/complete")
def complete_mock_interview(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user_email = require_user(job_agent_session)
    session_id = int(payload.get("session_id") or 0)
    answers = payload.get("answers") or []
    if not session_id:
        raise HTTPException(status_code=400, detail="Interview session id is required.")
    if not isinstance(answers, list):
        raise HTTPException(status_code=400, detail="Interview answers must be a list.")
    session = mock_interview_session(user_email, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    try:
        proctor.require_active(user_email, "mock_interview", session_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    session_questions = session.get("questions") or []
    scorecard = _score_mock_interview(
        answers,
        session_questions,
        roles=tuple(session.get("roles") or ()),
        skills=tuple(session.get("skills") or ()),
        interview_mode=_interview_mode_for_limit(len(session_questions)),
    )
    saved = complete_mock_interview_session(
        user_email,
        session_id,
        answers=answers,
        score=scorecard["score"],
        feedback=scorecard,
    )
    proctor.finish(user_email, "mock_interview", session_id)
    _record_baseline(user_email, "mock_interview", scorecard.get("score"), "first mock interview")
    metrics.emit(
        "mock_interview_completed", user_email=user_email, value=float(scorecard.get("score") or 0),
        job_specific=bool(session.get("job_id")), answered=int(scorecard.get("answered") or 0),
        coding_questions=sum(1 for item in session_questions if item.get("answer_mode") == "code"),
        llm_score=scorecard.get("llm_score"), local_score=scorecard.get("local_score"),
    )
    return {"session": saved, "scorecard": scorecard}


@app.get("/api/mock-interview/history")
def mock_interview_history(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    return {"sessions": latest_mock_interviews(user_email, limit=3)}


@app.get("/api/mock-test/options")
def mock_test_options(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Job leads the user can take a test for, newest run first."""
    user_email = require_user(job_agent_session)
    profile = _profile_for_user(user_email)
    return {
        "jobs": [_mock_test_job_summary(job, run_id) for run_id, job in _mock_test_candidate_jobs(user_email)],
        "profile": {"target_roles": profile_terms(profile.get("target_roles")), "skills": profile_terms(profile.get("skills"))},
        "lengths": {name: count for name, count in MOCK_TEST_LENGTHS.items()},
        "difficulties": list(MOCK_TEST_DIFFICULTIES),
    }


@app.post("/api/mock-test/start")
def start_mock_test(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user_email = require_user(job_agent_session)
    enforce_limit("mock_test", user_email)
    length = str(payload.get("length") or "standard").strip().lower()
    difficulty = str(payload.get("difficulty") or "mixed").strip().lower()
    if length not in MOCK_TEST_LENGTHS:
        raise HTTPException(status_code=400, detail="Test length must be quick, standard, or full.")
    if difficulty not in MOCK_TEST_DIFFICULTIES:
        raise HTTPException(status_code=400, detail="Difficulty must be mixed, easy, medium, or hard.")
    job_id = str(payload.get("job_id") or "").strip()
    run_id = int(payload.get("run_id") or 0) or None
    job: dict | None = None
    if job_id:
        job = _mock_test_job(user_email, job_id, run_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job lead not found in your recent runs.")
    if payload.get("proctor_ready") is not True:
        raise HTTPException(status_code=428, detail="Enable camera and microphone, pass the room check, and enter fullscreen before starting.")
    profile = _profile_for_user(user_email)
    with _mock_test_start_lock:
        # Weekly per-account quota, checked before any LLM question generation.
        quotas.check("mock_test", user_email)
        test = build_mock_test(
            job,
            profile,
            length=length,
            difficulty=difficulty,
            seen_question_ids=mock_test_question_history(user_email),
            seed=secrets.token_hex(8),
        )
        test_id = create_mock_test(
            user_email,
            run_id=run_id if job else None,
            job_id=job_id,
            job_title=str((job or {}).get("title") or "General practice"),
            company=str((job or {}).get("company") or ""),
            length=length,
            difficulty=difficulty,
            topics=test["topics"],
            questions=test["questions"],
            time_limit_seconds=test["time_limit_seconds"],
        )
        proctor.start(user_email, "mock_test", test_id)
    record = mock_test_record(user_email, test_id) or {}
    metrics.emit("mock_test_started", user_email=user_email, job_specific=bool(job), length=length, difficulty=difficulty,
                 coding_questions=sum(1 for item in test["questions"] if item.get("kind") == "code"))
    return {**_mock_test_client_payload(record), "usage": quotas.usage("mock_test", user_email)}


@app.post("/api/mock-test/submit")
def submit_mock_test(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user_email = require_user(job_agent_session)
    test_id = int(payload.get("test_id") or 0)
    if not test_id:
        raise HTTPException(status_code=400, detail="Test id is required.")
    record = mock_test_record(user_email, test_id)
    if not record:
        raise HTTPException(status_code=404, detail="Mock test not found.")
    if record.get("status") == "completed":
        # A test is graded once; resubmitting returns the original scorecard.
        return {**_mock_test_client_payload(record), "already_submitted": True}
    try:
        proctor.require_active(user_email, "mock_test", test_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    answers = payload.get("answers") or {}
    if not isinstance(answers, (dict, list)):
        raise HTTPException(status_code=400, detail="Answers must be an object of question id to option index.")
    # Elapsed time is measured on the server from the stored start time, so a
    # paused or edited browser clock cannot hide an over-time submission.
    started = _parse_iso_time(record.get("started_at"))
    elapsed = (datetime.now(timezone.utc) - started).total_seconds() if started else float(payload.get("elapsed_seconds") or 0)
    job = _mock_test_job(user_email, str(record.get("job_id") or ""), record.get("run_id")) if record.get("job_id") else None
    previous_best = best_mock_test_percent(user_email, str(record.get("job_id") or ""), exclude_id=test_id) if record.get("job_id") else None
    scorecard = grade_mock_test(
        record.get("questions") or [],
        answers,
        elapsed_seconds=elapsed,
        time_limit_seconds=int(record.get("time_limit_seconds") or 0),
        question_seconds=payload.get("question_seconds") if isinstance(payload.get("question_seconds"), dict) else None,
        job=job or {"title": record.get("job_title")},
        previous_best=previous_best,
    )
    stored_answers = {item["id"]: item["selected_index"] for item in scorecard["review"]}
    saved = complete_mock_test(user_email, test_id, answers=stored_answers, scorecard=scorecard) or record
    proctor.finish(user_email, "mock_test", test_id)
    _record_baseline(user_email, "mock_test", scorecard.get("percent"), "first mock test")
    metrics.emit("mock_test_completed", user_email=user_email, value=float(scorecard.get("percent") or 0),
                 job_specific=bool(record.get("job_id")), questions=int(scorecard.get("total") or 0),
                 timed_out=bool((scorecard.get("time") or {}).get("submitted_after_time_limit")))
    return _mock_test_client_payload(saved)


@app.get("/api/mock-test/history")
def mock_test_history(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    return {"tests": [_mock_test_history_item(record) for record in latest_mock_tests(user_email, limit=10)]}


@app.get("/api/mock-test/{test_id}")
def mock_test_detail(test_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    record = mock_test_record(user_email, test_id)
    if not record:
        raise HTTPException(status_code=404, detail="Mock test not found.")
    return _mock_test_client_payload(record)


# ---------------------------------------------------------------------------
# Human-in-the-loop approval queue for recruiter emails
# ---------------------------------------------------------------------------
@app.get("/api/approvals")
def list_approvals(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    return approvals.overview(require_user(job_agent_session))


@app.post("/api/approvals/{item_id}/approve")
def approve_application(item_id: int, payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    subject = payload.get("subject")
    body = payload.get("body")
    item = approvals.approve(
        user_email, item_id,
        subject=str(subject) if subject is not None else None,
        body=str(body) if body is not None else None,
        confirmed=payload.get("confirm") is True,
    )
    # The email goes out after the undo window with the job-specific resume attached; start it now if needed.
    stored = ops_db.outbox_item(user_email, item_id) or {}
    if stored.get("job_key"):
        _ensure_tailored_resume(user_email, stored.get("run_id"), str(stored["job_key"]))
    return {"item": item, **{key: value for key, value in approvals.overview(user_email).items() if key != "items"}}


@app.post("/api/approvals/{item_id}/undo")
def undo_application(item_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    return {"item": approvals.undo(require_user(job_agent_session), item_id)}


@app.post("/api/approvals/{item_id}/reject")
def reject_application(item_id: int, payload: Annotated[dict | None, Body()] = None, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    reason = str((payload or {}).get("reason") or "")
    return {"item": approvals.reject(require_user(job_agent_session), item_id, reason)}


# ---------------------------------------------------------------------------
# Feedback that becomes live quality labels
# ---------------------------------------------------------------------------
LEAD_FEEDBACK_REASONS = {"role", "location", "seniority", "skills", "salary", "company", "duplicate", "expired", "other", ""}


def _run_job(user_email: str, run_id: int, job_id: str) -> tuple[dict, int]:
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    for rank, job in enumerate((run.get("payload") or {}).get("jobs") or [], start=1):
        if isinstance(job, dict) and _mock_test_job_id(job) == job_id:
            return job, rank
    raise HTTPException(status_code=404, detail="Job lead not found in this run.")


@app.post("/api/runs/{run_id}/feedback")
def lead_feedback(run_id: int, payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    enforce_limit("feedback", user_email)
    verdict = str(payload.get("verdict") or "").strip().lower()
    reason = str(payload.get("reason") or "").strip().lower()
    if verdict not in {"relevant", "not_relevant"}:
        raise HTTPException(status_code=400, detail="Verdict must be relevant or not_relevant.")
    if reason not in LEAD_FEEDBACK_REASONS:
        raise HTTPException(status_code=400, detail="Unknown reason.")
    job_id = str(payload.get("job_id") or "").strip().lower()
    job, rank = _run_job(user_email, run_id, job_id)
    ops_db.save_lead_feedback(
        user_email, run_id=run_id, job_key=job_id, portal=str(job.get("portal") or ""), title=str(job.get("title") or ""),
        verdict=verdict, reason=reason if verdict == "not_relevant" else "", note=str(payload.get("note") or "")[:300],
        rank=rank, match_score=int(job.get("match_score") or 0),
    )
    metrics.emit("lead_feedback", user_email=user_email, run_id=run_id, verdict=verdict, reason=reason, rank=rank,
                 portal=job.get("portal"), not_relevant=int(verdict == "not_relevant"))
    return {"status": "saved", "job_id": job_id, "verdict": verdict, "reason": reason}


@app.get("/api/runs/{run_id}/feedback")
def run_feedback(run_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    return {"feedback": ops_db.lead_feedback_for_run(user_email, run_id)}


@app.post("/api/events/lead-click")
def lead_click(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    enforce_limit("feedback", user_email)
    metrics.emit(
        "lead_click", user_email=user_email, run_id=int(payload.get("run_id") or 0),
        rank=int(payload.get("rank") or 0), portal=str(payload.get("portal") or "")[:40],
    )
    return {"status": "ok"}


@app.post("/api/mock-interview/{session_id}/rating")
def rate_interview_feedback(session_id: int, payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    enforce_limit("feedback", user_email)
    if not mock_interview_session(user_email, session_id):
        raise HTTPException(status_code=404, detail="Interview session not found.")
    try:
        rating = int(payload.get("rating"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Rating must be 1 to 5.") from None
    if not 1 <= rating <= 5:
        raise HTTPException(status_code=400, detail="Rating must be 1 to 5.")
    unfair = payload.get("unfair") is True
    comment = str(payload.get("comment") or "")[:500]
    if unfair:
        ops_db.save_content_report(user_email, kind="interview_feedback", item_id=str(session_id), reason="unfair", note=comment)
    metrics.emit("interview_feedback_rating", user_email=user_email, rating=rating, unfair=unfair)
    return {"status": "saved", "rating": rating, "unfair": unfair}


@app.post("/api/mock-test/report-question")
def report_mock_test_question(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    enforce_limit("feedback", user_email)
    record = mock_test_record(user_email, int(payload.get("test_id") or 0))
    question_id = str(payload.get("question_id") or "")
    if not record or not any(str(item.get("id")) == question_id for item in record.get("questions") or []):
        raise HTTPException(status_code=404, detail="Question not found in your test.")
    reason = str(payload.get("reason") or "wrong_answer")[:40]
    ops_db.save_content_report(user_email, kind="mock_test_question", item_id=question_id, reason=reason, note=str(payload.get("note") or "")[:500])
    metrics.emit("question_reported", user_email=user_email, reason=reason)
    return {"status": "reported"}


# ---------------------------------------------------------------------------
# Privacy (DPDP Act 2023): consent, export, deletion, audit trail
# ---------------------------------------------------------------------------
@app.get("/api/account/privacy")
def account_privacy(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    return {
        "consent": ops_db.consent_status(user_email), "current_version": privacy.CONSENT_VERSION,
        "has_consent": privacy.has_consent(user_email), "purpose": privacy.PURPOSE, "retention_days": privacy.retention_days(),
    }


@app.post("/api/account/consent")
def account_consent(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    return privacy.give_consent(require_user(job_agent_session))


@app.get("/api/account/export")
def account_export(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> Response:
    user_email = require_user(job_agent_session)
    ops_db.audit(user_email, "data_exported")
    body = json.dumps(privacy.export_user_data(user_email), ensure_ascii=False, indent=2, default=str)
    return Response(body, media_type="application/json", headers={"Content-Disposition": 'attachment; filename="job-hunting-agent-my-data.json"', "Cache-Control": "no-store"})


@app.get("/api/account/audit")
def account_audit(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    return {"entries": ops_db.audit_entries(require_user(job_agent_session), limit=100)}


@app.post("/api/account/delete")
def account_delete(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> JSONResponse:
    user_email = require_user(job_agent_session)
    enforce_limit("account_delete", user_email)
    if normalize_email(str(payload.get("confirm_email") or "")) != user_email:
        raise HTTPException(status_code=400, detail="Type your email address exactly to confirm deletion.")
    scheduler = schedulers.get(user_email)
    if scheduler:
        scheduler.stop()
    result = privacy.delete_user_data(user_email, data_root=DATA_DIR)
    response = JSONResponse({"status": "deleted", "detail": result})
    response.delete_cookie(SESSION_COOKIE)
    return response


# ---------------------------------------------------------------------------
# Admin: production metrics and alerts
# ---------------------------------------------------------------------------
@app.get("/api/admin/metrics")
def admin_metrics(days: int = Query(default=7, ge=1, le=90), job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    require_admin(job_agent_session)
    return metrics.summary(days)


@app.get("/admin/metrics", response_class=HTMLResponse)
def admin_metrics_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/admin/login", status_code=303)
    if not access.is_admin(user_email):
        raise HTTPException(status_code=403, detail="Admin access required.")
    from .pages import admin_metrics_page as render

    return _localized(render(user_email), jha_lang)


MAX_EXTRACT_BYTES = 10 * 1024 * 1024


@app.post("/api/resume/extract")
async def extract_resume_details(
    resume: Annotated[UploadFile | None, File()] = None,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """Read Name, Email, Phone and Skills from an uploaded resume ("Fill from my resume").

    The file is parsed in a temporary folder and deleted; it is not saved as
    the user's resume. The run still uploads it as before.
    """
    user_email = require_user(job_agent_session)
    if not resume or not resume.filename:
        raise HTTPException(status_code=400, detail="Choose a resume file first.")
    suffix = Path(resume.filename).suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail="Upload a PDF, DOCX, TXT, or MD resume.")
    enforce_limit("resume_extract", user_email)
    data = await resume.read(MAX_EXTRACT_BYTES + 1)
    if len(data) > MAX_EXTRACT_BYTES:
        raise HTTPException(status_code=413, detail="This file is larger than 10 MB. Upload a smaller resume.")
    if not data:
        raise HTTPException(status_code=400, detail="This file is empty.")

    def _parse() -> dict:
        from .profile_extract import extract_profile
        from .resume import parse_resume

        with tempfile.TemporaryDirectory(prefix="resume-extract-") as folder:
            path = Path(folder) / f"resume{suffix}"
            path.write_bytes(data)
            return extract_profile(path, parse_resume(path))

    try:
        details = await run_in_threadpool(_parse)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # A damaged file must not become a 500 page.
        raise HTTPException(status_code=422, detail="We couldn't read this file. Upload a PDF or DOCX version of your resume.") from exc
    metrics.emit("resume_details_extracted", user_email=user_email, found=len(details["found"]))
    return details


# ------------------------------------------------------------ job descriptions
def _candidate_evidence(user_email: str) -> tuple[list[str], str]:
    """The student's own skills and resume text, for matching a job description."""
    profile = _profile_for_user(user_email)
    skills = list(_split_csv(profile.get("skills", "")))
    latest = _active_run(user_email)
    snapshot = (((latest or {}).get("payload") or {}).get("improved_resume") or {}).get("_resume_snapshot") or {}
    text = str(snapshot.get("text") or "")
    if not text:
        try:
            from .resume import parse_resume

            text = parse_resume(_stored_resume_path(user_email)).text
        except Exception:  # no resume yet, or it cannot be read: match on profile skills only
            text = ""
    return skills, text


def _stored_resume_path(user_email: str) -> Path:
    saved = user_profile(user_email) or {}
    path = Path(saved.get("resume_path") or "")
    if saved.get("resume_path") and path.exists():
        return path
    if saved.get("resume_uri"):
        return download_file(saved["resume_uri"], _user_upload_dir(user_email))
    raise HTTPException(status_code=409, detail="Upload your resume on Run & profile first.")


def _job_description_view(user_email: str, record: dict, shared: dict[int, str] | None = None) -> dict:
    from .job_prep import as_job, job_id, likely_questions

    profile = _profile_for_user(user_email)
    if shared is None:
        shared = _shared_jd_names(user_email)
    job = as_job(record)
    resume = record.get("resume") or {}
    return {
        "id": record["id"],
        "job_id": job_id(record["id"]),
        "company": record.get("company") or "",
        "title": record.get("title") or "",
        "file_name": record.get("file_name") or "",
        "created_at": datetime.fromtimestamp(float(record.get("ts") or 0), tz=timezone.utc).isoformat(),
        "description": record.get("description") or "",
        "analysis": record.get("analysis") or {},
        "questions": likely_questions(job, area=str(profile.get("job_area") or ""),
                                      years=float(profile.get("experience_years") or 0)),
        "resume": {key: resume.get(key) for key in ("status", "error", "validation", "change_summary") if key in resume},
        "required_experience": job.get("required_experience"),
        "shared_by": shared.get(int(record.get("id") or 0), ""),
    }


def _shared_jd_names(user_email: str) -> dict[int, str]:
    """Job descriptions the student's placement team shared: record id -> institution name."""
    from . import institution_db

    mapping = institution_db.shared_jd_ids_for(user_email)
    names = {item["institution_id"]: item["name"] for item in institution_db.memberships(user_email)}
    return {record_id: names.get(institution_id, "Your placement team") for record_id, institution_id in mapping.items()}


async def _read_job_description_input(file: UploadFile | None, text: str) -> tuple[str, str]:
    """The job description text from a pasted box or an uploaded PDF/Word/text file, and the file name."""
    from .job_prep import MIN_DESCRIPTION_CHARS, clean_description

    file_name = ""
    if file is not None and file.filename:
        suffix = Path(file.filename).suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt", ".md"}:
            raise HTTPException(status_code=400, detail="Upload the job description as a PDF, Word (DOCX) or text file.")
        data = await file.read(MAX_EXTRACT_BYTES + 1)
        if len(data) > MAX_EXTRACT_BYTES:
            raise HTTPException(status_code=413, detail="This file is larger than 10 MB.")

        def _read() -> str:
            from .resume import parse_resume

            with tempfile.TemporaryDirectory(prefix="jd-") as folder:
                path = Path(folder) / f"jd{suffix}"
                path.write_bytes(data)
                return parse_resume(path).text

        try:
            text = await run_in_threadpool(_read)
        except Exception as exc:
            raise HTTPException(status_code=422, detail="We couldn't read this file. Paste the text instead.") from exc
        file_name = Path(file.filename).name[:120]
    description = clean_description(text)
    if len(description) < MIN_DESCRIPTION_CHARS:
        raise HTTPException(status_code=400, detail="Paste the full job description (at least a few lines).")
    return description, file_name


@app.post("/api/job-descriptions")
async def add_job_description(
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str, Form()] = "",
    company: Annotated[str, Form()] = "",
    title: Annotated[str, Form()] = "",
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """Read a job description once (pasted, or a PDF/Word file) and prepare the student for it."""
    from . import prep_db
    from .job_prep import analyse, guess_company, guess_title

    user_email = require_user(job_agent_session)
    enforce_limit("job_description", user_email)
    description, file_name = await _read_job_description_input(file, text)
    if prep_db.count_job_descriptions(user_email) >= prep_db.MAX_DESCRIPTIONS:
        raise HTTPException(status_code=409, detail=f"You can keep up to {prep_db.MAX_DESCRIPTIONS} job descriptions. Delete one first.")
    skills, resume_text = await run_in_threadpool(_candidate_evidence, user_email)
    analysis = analyse(description, skills, resume_text)
    record_id = prep_db.save_job_description(
        user_email,
        company=" ".join(company.split())[:80] or guess_company(description),
        title=" ".join(title.split())[:80] or guess_title(description),
        description=description, file_name=file_name, analysis=analysis,
    )
    metrics.emit("job_description_added", user_email=user_email, uploaded=bool(file_name),
                 skills=analysis["required_count"], match_percent=analysis["match_percent"])
    return _job_description_view(user_email, prep_db.job_description(user_email, record_id) or {})


@app.get("/api/job-descriptions")
def list_job_descriptions(job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> dict:
    from . import prep_db

    user_email = require_user(job_agent_session)
    shared = _shared_jd_names(user_email)
    return {"items": [_job_description_view(user_email, record, shared) for record in prep_db.job_descriptions(user_email)]}


@app.delete("/api/job-descriptions/{item_id}")
def remove_job_description(item_id: int, job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> dict:
    from . import prep_db

    user_email = require_user(job_agent_session)
    if not prep_db.delete_job_description(user_email, item_id):
        raise HTTPException(status_code=404, detail="Job description not found.")
    return {"status": "deleted", "id": item_id}


@app.post("/api/job-descriptions/{item_id}/resume")
def prepare_job_description_resume(item_id: int, job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> dict:
    """Start building a resume tailored to this job description (from the student's own resume only)."""
    from . import prep_db

    user_email = require_user(job_agent_session)
    record = prep_db.job_description(user_email, item_id)
    if not record:
        raise HTTPException(status_code=404, detail="Job description not found.")
    if (record.get("resume") or {}).get("status") == "ready":
        return {"status": "ready"}
    enforce_limit("tailored_resume", user_email)
    _stored_resume_path(user_email)  # 409 with a clear message when there is no resume yet
    prep_db.update_job_description_resume(user_email, item_id, {"status": "preparing"})
    _submit_document_task(f"jd:{user_email}:{item_id}", _prepare_job_description_resume, user_email, item_id)
    return {"status": "preparing"}


def _jd_document_inputs(user_email: str) -> tuple[Resume, AtsReport, AppConfig, str]:
    """Resume, ATS report and settings for tailoring: the latest run's, else built from the saved profile."""
    latest = _active_run(user_email)
    payload = (latest or {}).get("payload") or {}
    if ((payload.get("improved_resume") or {}).get("_resume_snapshot") or {}).get("text") and payload.get("_config_snapshot"):
        return _document_inputs(payload)
    from .ats import score_resume
    from .resume import parse_resume

    saved = user_profile(user_email) or {}
    config = _config_for_user(user_email, _config_from_payload(saved.get("profile_payload") or {}))
    resume = parse_resume(_stored_resume_path(user_email))
    report = score_resume(resume, config.profile)
    return resume, report, config, hashlib.sha256(resume.text.encode("utf-8")).hexdigest()


def _prepare_job_description_resume(user_email: str, item_id: int) -> None:
    from . import prep_db
    from .job_prep import as_job

    try:
        record = prep_db.job_description(user_email, item_id)
        if not record:
            return
        resume, report, config, resume_hash = _jd_document_inputs(user_email)
        job = _job_from_payload(as_job(record))
        from .resume_templates import DEFAULT_TEMPLATE

        template = DEFAULT_TEMPLATE
        key = document_cache_key(resume_hash, config.profile, config.application.resume_page_target, job, template=template)
        artifact, _ = cached_document(
            config.application.data_dir, key,
            lambda output: write_tailored_resume(resume, report, config.profile, output, job,
                                                 page_target=config.application.resume_page_target, template=template),
        )
        artifact = _publish_document_artifact(artifact, user_email, f"jd-{item_id}", "tailored")
        artifact["change_summary"] = change_summary(resume, job, artifact)
        prep_db.update_job_description_resume(user_email, item_id, {**artifact, "status": "ready"})
        _emit_document_ready(user_email, "job_description", artifact)
    except HTTPException as exc:
        prep_db.update_job_description_resume(user_email, item_id, {"status": "failed", "error": str(exc.detail)})
    except Exception:  # noqa: BLE001 - shown to the student as a retryable failure
        import logging

        logging.getLogger(__name__).exception("Tailored resume for a job description failed")
        prep_db.update_job_description_resume(user_email, item_id, {"status": "failed", "error": "We couldn't build this resume. Try again."})


@app.get("/api/job-descriptions/{item_id}/resume.{file_format}")
def download_job_description_resume(item_id: int, file_format: str,
                                    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None):
    from . import prep_db

    user_email = require_user(job_agent_session)
    record = prep_db.job_description(user_email, item_id)
    resume = (record or {}).get("resume") or {}
    if not record or resume.get("status") != "ready":
        raise HTTPException(status_code=404, detail="The tailored resume is not ready yet.")
    return _resume_file_response(resume, file_format)


def _cached_json(request: Request, payload: dict) -> Response:
    """A large, rarely changing list: gzip it and let the browser keep it for a day."""
    import gzip

    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    headers = {"Cache-Control": "private, max-age=86400", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", "").lower():
        headers["Content-Encoding"] = "gzip"
        body = gzip.compress(body, compresslevel=6)
    return Response(content=body, media_type="application/json", headers=headers)


@app.get("/api/roles")
def role_suggestions(request: Request, job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> Response:
    """Job titles for the Target roles suggestions; filtered in the browser as the user types."""
    require_user(job_agent_session)
    from .role_catalog import catalog_payload

    return _cached_json(request, catalog_payload())


@app.get("/api/locations")
def location_suggestions(request: Request, job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> Response:
    """Places for the Locations picker: Indian cities by state, Anywhere in India, Remote and abroad."""
    require_user(job_agent_session)
    from .locations import payload as locations_payload

    return _cached_json(request, locations_payload())


@app.get("/api/usage")
def usage_this_week(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """This calendar week's mock interview and mock test usage for the signed-in account."""
    user_email = require_user(job_agent_session)
    return {"usage": quotas.usage_summary(user_email)}


@app.get("/history", response_class=HTMLResponse)
def history_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/login", status_code=303)
    from .pages import history_page as render

    return _localized(render(user_email, is_admin=access.is_admin(user_email)), jha_lang)


@app.get("/progress", response_class=HTMLResponse)
def progress_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/login", status_code=303)
    from .pages import progress_page as render

    return _localized(render(user_email, is_admin=access.is_admin(user_email)), jha_lang)


# ------------------------------------------------------------ placement teams (institutions)
# Kairoz admins (JOB_AGENT_ADMIN_EMAILS) create institutions and name their admins. Institution
# admins invite students by email. A student's progress is visible to an institution only after
# the student accepts, and stops when they stop sharing.
REMINDER_GAP_SECONDS = 3 * 24 * 60 * 60
DEFAULT_REMINDER = ("Your placement team asks you to continue your preparation: update your resume, "
                    "take a mock test or practise a mock interview.")


def _email_configured() -> bool:
    if EMAIL_PROVIDER == "ses":
        return _ses_sender_configured()
    return all(os.getenv(name, "") for name in ("JOB_AGENT_SMTP_HOST", "JOB_AGENT_SMTP_USERNAME", "JOB_AGENT_SMTP_PASSWORD"))


def _send_notice_email(to_email: str, subject: str, body: str) -> bool:
    """Best-effort plain email for invitations and reminders. False when email is not set up or sending fails."""
    if not _email_configured():
        return False
    try:
        if EMAIL_PROVIDER == "ses":
            from_email = os.getenv("JOB_AGENT_SES_FROM", os.getenv("JOB_AGENT_SMTP_FROM", "")).strip()
            _ses_client().send_email(
                FromEmailAddress=from_email, Destination={"ToAddresses": [to_email]},
                Content={"Simple": {"Subject": {"Data": subject, "Charset": "UTF-8"}, "Body": {"Text": {"Data": body, "Charset": "UTF-8"}}}},
            )
            return True
        smtp_user = os.getenv("JOB_AGENT_SMTP_USERNAME", "")
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = os.getenv("JOB_AGENT_SMTP_FROM", smtp_user)
        message["To"] = to_email
        message.set_content(body)
        with smtplib.SMTP(os.getenv("JOB_AGENT_SMTP_HOST", ""), int(os.getenv("JOB_AGENT_SMTP_PORT", "587"))) as smtp:
            smtp.starttls()
            smtp.login(smtp_user, os.getenv("JOB_AGENT_SMTP_PASSWORD", ""))
            smtp.send_message(message)
        return True
    except Exception as exc:  # never fail the request because a notice email did not go out
        print(f"[job-agent] Notice email failed: {type(exc).__name__}")
        return False


def _email_list(text: str) -> tuple[list[str], list[str]]:
    """Valid, de-duplicated emails from text separated by commas, semicolons, spaces or new lines."""
    valid, invalid = [], []
    for item in re.split(r"[\s,;]+", str(text or "")):
        if not item:
            continue
        email = normalize_email(item)
        if not EMAIL_PATTERN.fullmatch(email):
            invalid.append(item[:80])
        elif email not in valid:
            valid.append(email)
    return valid, invalid


def _invite_rows(text: str) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """One student per line: email, batch, course, specialisation (only the email is required)."""
    rows, errors, seen = [], [], set()
    for number, line in enumerate(str(text or "").splitlines(), start=1):
        cells = [cell.strip().strip('"') for cell in re.split(r"[,;\t]", line)]
        if not any(cells):
            continue
        email = normalize_email(cells[0])
        if not EMAIL_PATTERN.fullmatch(email):
            if number == 1 and "mail" in cells[0].lower():
                continue  # a header row from a spreadsheet
            errors.append({"line": str(number), "text": line[:80]})
            continue
        if email in seen:
            continue
        seen.add(email)
        rows.append({"email": email, "batch": cells[1] if len(cells) > 1 else "", "course": cells[2] if len(cells) > 2 else "",
                     "specialisation": cells[3] if len(cells) > 3 else ""})
    return rows, errors


def require_institution_admin(session_cookie: str | None, institution_id: int) -> tuple[str, dict]:
    from . import institution_db

    user_email = require_user(session_cookie)
    record = institution_db.institution(institution_id)
    if not record:
        raise HTTPException(status_code=404, detail="Institution not found.")
    if not institution_db.is_admin(user_email, institution_id):
        raise HTTPException(status_code=403, detail="Only this institution's placement team can open this.")
    return user_email, record


def _share_jd_with_students(institution_id: int, jd_id: int, emails: list[str]) -> int:
    """Copy a shared job description into each student's own list, matched against their resume."""
    from . import institution_db, prep_db
    from .job_prep import analyse

    jd = institution_db.shared_jd(institution_id, jd_id)
    if not jd:
        return 0
    already = {item["user_email"] for item in institution_db.copies(institution_id) if item["institution_jd_id"] == jd_id}
    shared = 0
    for email in emails:
        if email in already or prep_db.count_job_descriptions(email) >= prep_db.MAX_DESCRIPTIONS:
            continue
        try:
            skills, resume_text = _candidate_evidence(email)
        except Exception:  # no resume yet: match on nothing, the student still gets the JD and questions
            skills, resume_text = [], ""
        record_id = prep_db.save_job_description(
            email, company=jd.get("company") or "", title=jd.get("title") or "", description=jd["description"],
            file_name=jd.get("file_name") or "", analysis=analyse(jd["description"], skills, resume_text),
        )
        institution_db.record_copy(institution_id, jd_id, email, record_id)
        shared += 1
    return shared


def _jd_targets(institution_id: int, batches: list[str]) -> list[str]:
    from . import institution_db

    return [row["user_email"] for row in institution_db.students(institution_id, status="active")
            if not batches or (row.get("batch") or "") in batches]


def _share_existing_jds(institution_id: int, email: str, batch: str) -> None:
    """A student who joins later gets the open job descriptions meant for their programme and batch."""
    from . import campus, campus_db

    member = campus_db.member_by_email(institution_id, email) or {}
    programmes, batches = campus._lookups(institution_id)
    for jd in campus_db.jobs(institution_id):
        if not campus.job_open(jd):
            continue
        if jd.get("batches") and batch not in jd["batches"]:
            continue      # an older job description shared with named batches
        if campus.eligibility({**jd, "min_cgpa": None, "max_backlogs": None}, member, programmes, batches):
            continue
        _share_jd_with_students(institution_id, jd["id"], [email])


def _send_invites(institution_name: str, emails: list[str], base_url: str) -> None:
    from .institution_db import SHARED_WITH_INSTITUTION

    shared = "\n".join(f"- {item}" for item in SHARED_WITH_INSTITUTION)
    for email in emails:
        _send_notice_email(
            email, f"{institution_name} invited you to Job Hunting Agent",
            f"{institution_name}'s placement team invited you to share your placement preparation with them.\n\n"
            f"Sign in at {base_url} with this email address ({email}) and open Privacy & my data to accept or decline.\n\n"
            f"If you accept, they can see:\n{shared}\n\nThey cannot see your resume file, your answers or your recruiter emails. "
            "You can stop sharing at any time.",
        )


# ---- Kairoz admins
@app.get("/api/admin/institutions")
def admin_list_institutions(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_admin(job_agent_session)
    return {"items": institution_db.institutions()}


@app.post("/api/admin/institutions")
def admin_create_institution(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_admin(job_agent_session)
    name = " ".join(str(payload.get("name") or "").split())[:120]
    admins, invalid = _email_list(str(payload.get("admins") or ""))
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Enter the institution's name.")
    if invalid:
        raise HTTPException(status_code=400, detail=f"Check these emails: {', '.join(invalid[:5])}.")
    if not admins:
        raise HTTPException(status_code=400, detail="Add at least one placement team email.")
    institution_id = institution_db.create_institution(name, user_email, admins)
    metrics.emit("institution_created", user_email=user_email, admins=len(admins))
    return {"id": institution_id, "items": institution_db.institutions()}


@app.post("/api/admin/institutions/{institution_id}/admins")
def admin_add_institution_admins(institution_id: int, payload: Annotated[dict, Body()],
                                 job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_admin(job_agent_session)
    if not institution_db.institution(institution_id):
        raise HTTPException(status_code=404, detail="Institution not found.")
    admins, invalid = _email_list(str(payload.get("emails") or ""))
    if invalid or not admins:
        raise HTTPException(status_code=400, detail="Enter valid email addresses.")
    institution_db.add_admins(institution_id, admins, user_email)
    return {"items": institution_db.institutions()}


@app.post("/api/admin/institutions/{institution_id}/admins/remove")
def admin_remove_institution_admin(institution_id: int, payload: Annotated[dict, Body()],
                                   job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_admin(job_agent_session)
    email = normalize_email(str(payload.get("email") or ""))
    if email not in {row for row in next((i["admins"] for i in institution_db.institutions() if i["id"] == institution_id), [])}:
        raise HTTPException(status_code=404, detail="Not an admin of this institution.")
    institution_db.remove_member(institution_id, email)
    return {"items": institution_db.institutions()}


@app.get("/admin/institutions", response_class=HTMLResponse)
def admin_institutions_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    user_email = current_user_email(job_agent_session)
    if not user_email:
        return RedirectResponse("/admin/login", status_code=303)
    if not access.is_admin(user_email):
        raise HTTPException(status_code=403, detail="Admin access required.")
    from .institution_pages import admin_institutions_page as render

    return _localized(render(user_email), jha_lang)


# ---- account requests: a college asks, a Kairoz admin approves
NEXT_COOKIE = "jha_next"
NEXT_PAGES = {"/institutions/request"}  # only these pages can be returned to after sign-in (no open redirect)
STUDENT_RANGES = ("Under 200", "200 to 1,000", "1,000 to 5,000", "More than 5,000")


@app.get("/institutions/request", response_class=HTMLResponse)
def institution_request_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
                             jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    from .institution_pages import request_page

    # No sign-in needed: a new placement team is blocked from signing in until Kairoz approves. Nothing is created
    # before that, and signing in afterwards still needs the code sent to this email.
    user_email = current_user_email(job_agent_session) or ""
    return _localized(request_page(user_email, STUDENT_RANGES, is_admin=bool(user_email) and access.is_admin(user_email)), jha_lang)


@app.get("/api/institution-requests/mine")
def my_institution_requests(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_user(job_agent_session)
    return {"items": [_request_view(item, admin=False) for item in institution_db.requests_for(user_email)],
            "manages": institution_db.admin_institutions(user_email)}


def _request_view(item: dict, *, admin: bool) -> dict:
    stamp = lambda value: datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat() if value else ""  # noqa: E731
    view = {key: item.get(key) for key in ("id", "institution_name", "contact_name", "role", "city", "website", "students", "status",
                                           "decision_note", "institution_id")}
    view.update(created_at=stamp(item.get("created_at")), decided_at=stamp(item.get("decided_at")),
                status="pending" if item.get("status") == "approving" else item.get("status"))
    if admin:
        view.update(email=item["user_email"], phone=item.get("phone") or "", message=item.get("message") or "",
                    extra_admins=item.get("extra_admins") or [], personal_email=item.get("personal_email"),
                    decided_by=item.get("decided_by") or "")
    return view


def _notify_kairoz(subject: str, body: str) -> None:
    # Explicit admin emails (and JOB_AGENT_ACCESS_NOTIFY_EMAILS); domain admins are not a list we can email.
    for email in sorted(access._csv("JOB_AGENT_ADMIN_EMAILS") | access._csv("JOB_AGENT_ACCESS_NOTIFY_EMAILS")):
        _send_notice_email(email, subject, body)


@app.post("/api/institution-requests")
def create_institution_request(request: Request, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """A placement officer asks for an account. Nothing is created until a Kairoz admin approves it."""
    from . import institution_db

    signed_in = current_user_email(job_agent_session)
    if signed_in:
        user_email = signed_in
    else:
        if not str(payload.get("email") or "").strip():
            raise HTTPException(status_code=400, detail="Enter your official email.")
        user_email = _validated_email(str(payload.get("email") or ""))
        enforce_limit("register_ip", _client_ip(request))
    enforce_limit("institution_request", user_email)
    text = lambda key, limit: " ".join(str(payload.get(key) or "").split())[:limit]  # noqa: E731
    details = {
        "institution_name": text("institution_name", 120), "contact_name": text("contact_name", 80), "role": text("role", 80),
        "phone": text("phone", 20), "city": text("city", 60), "website": text("website", 200), "students": text("students", 40),
        "message": str(payload.get("message") or "").strip()[:500],
    }
    if len(details["institution_name"]) < 3:
        raise HTTPException(status_code=400, detail="Enter the institution's full name.")
    if len(details["contact_name"]) < 2:
        raise HTTPException(status_code=400, detail="Enter your name.")
    if details["phone"] and not re.fullmatch(r"\+?[0-9][0-9 \-]{6,18}", details["phone"]):
        raise HTTPException(status_code=400, detail="Enter a phone number: +91 and the 10-digit number.")
    if details["website"] and not re.fullmatch(r"(https?://)?[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/\S*)?", details["website"]):
        raise HTTPException(status_code=400, detail="Enter the website like www.college.edu.in.")
    if details["students"] and details["students"] not in STUDENT_RANGES:
        raise HTTPException(status_code=400, detail="Choose how many students the institution has.")
    extra, invalid = _email_list(str(payload.get("extra_admins") or ""))
    extra = [email for email in extra if email != user_email]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Check these emails: {', '.join(invalid[:5])}.")
    if len(extra) > 4:
        raise HTTPException(status_code=400, detail="Add up to 4 more placement team emails. More can be added after approval.")
    details["extra_admins"] = extra
    if any(item["status"] in {"pending", "approving"} for item in institution_db.requests_for(user_email)):
        raise HTTPException(status_code=409, detail="You already have a request waiting for review.")
    if institution_db.admin_institutions(user_email):
        raise HTTPException(status_code=409, detail="This email already has a placement team account. Sign in on Placement team.")
    request_id = institution_db.save_request(user_email, details)
    ops_db.audit(user_email, "institution_account_requested", detail={"institution": details["institution_name"]})
    metrics.emit("institution_requested", user_email=user_email, personal_email=institution_db.personal_email(user_email))
    background_tasks.add_task(
        _notify_kairoz, f"New placement team request: {details['institution_name']}",
        f"{details['contact_name']} ({user_email}) asked for a placement team account for {details['institution_name']}.\n\n"
        f"Review it at {str(request.base_url).rstrip('/')}/admin/institutions",
    )
    return {"id": request_id, "status": "pending"}


@app.get("/api/admin/institution-requests")
def admin_institution_requests(status: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_admin(job_agent_session)
    wanted = status if status in institution_db.REQUEST_STATUSES else None
    items = institution_db.account_requests(None if wanted == "pending" else wanted)
    if wanted == "pending":
        items = [item for item in items if item["status"] in {"pending", "approving"}]
    return {"items": [_request_view(item, admin=True) for item in items]}


@app.post("/api/admin/institution-requests/{request_id}/approve")
def admin_approve_institution_request(request_id: int, request: Request, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                                      job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_admin(job_agent_session)
    item = institution_db.account_request(request_id)
    if not item:
        raise HTTPException(status_code=404, detail="Request not found.")
    name = " ".join(str(payload.get("name") or item["institution_name"]).split())[:120]
    note = str(payload.get("note") or "").strip()[:300]
    if len(name) < 3:
        raise HTTPException(status_code=400, detail="Enter the institution's name.")
    if not institution_db.claim_request(request_id, user_email):
        raise HTTPException(status_code=409, detail="This request was already decided.")
    try:
        institution_id = institution_db.create_institution(name, user_email, [item["user_email"], *item.get("extra_admins", [])])
    except Exception:
        institution_db.release_request(request_id)
        raise
    institution_db.finish_approval(request_id, institution_id, note)
    ops_db.audit(item["user_email"], "institution_account_approved", actor=user_email, detail={"institution": institution_id})
    base = str(request.base_url).rstrip("/")
    for email in [item["user_email"], *item.get("extra_admins", [])]:
        background_tasks.add_task(
            _send_notice_email, email, f"Your placement team account for {name} is ready",
            f"Your placement team account for {name} was approved.\n\nSign in at {base}/institution/login with {email} "
            "to invite your students." + (f"\n\nNote from Kairoz: {note}" if note else ""),
        )
    metrics.emit("institution_request_approved", user_email=user_email)
    return {"status": "approved", "institution_id": institution_id}


@app.post("/api/admin/institution-requests/{request_id}/reject")
def admin_reject_institution_request(request_id: int, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                                     job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_admin(job_agent_session)
    item = institution_db.account_request(request_id)
    if not item:
        raise HTTPException(status_code=404, detail="Request not found.")
    note = str(payload.get("note") or "").strip()[:300]
    if not institution_db.decide_request(request_id, approve=False, decided_by=user_email, note=note):
        raise HTTPException(status_code=409, detail="This request was already decided.")
    ops_db.audit(item["user_email"], "institution_account_rejected", actor=user_email)
    background_tasks.add_task(
        _send_notice_email, item["user_email"], f"About your placement team request for {item['institution_name']}",
        "We could not approve your placement team request." + (f"\n\nReason: {note}" if note else "")
        + "\n\nReply to this email or send a new request with your official college email.",
    )
    metrics.emit("institution_request_rejected", user_email=user_email)
    return {"status": "rejected"}


# ---- placement team
@app.get("/api/institutions/{institution_id}/students")
def institution_students(institution_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_institution_admin(job_agent_session, institution_id)
    rows = institution_db.students(institution_id)
    return {
        "items": [{"email": row["user_email"], "name": row.get("display_name") or "", "batch": row.get("batch") or "",
                   "course": row.get("course") or "", "specialisation": row.get("specialisation") or "", "status": row["status"],
                   "invited_at": datetime.fromtimestamp(float(row["invited_at"]), tz=timezone.utc).isoformat() if row.get("invited_at") else ""}
                  for row in rows],
        "options": institution_db.batches(institution_id),
        "email_configured": _email_configured(),
    }


@app.post("/api/institutions/{institution_id}/students")
async def institution_invite(
    institution_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    text: Annotated[str, Form()] = "",
    file: Annotated[UploadFile | None, File()] = None,
    send_email: Annotated[str, Form()] = "true",
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """Invite students from a pasted list or a CSV file: email, batch, course, specialisation."""
    from . import institution_db

    user_email, record = require_institution_admin(job_agent_session, institution_id)
    enforce_limit("institution_invite", user_email)
    if file is not None and file.filename:
        if Path(file.filename).suffix.lower() not in {".csv", ".txt"}:
            raise HTTPException(status_code=400, detail="Upload a CSV file (save the spreadsheet as CSV).")
        data = await file.read(2 * 1024 * 1024 + 1)
        if len(data) > 2 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="This file is larger than 2 MB.")
        text = data.decode("utf-8-sig", errors="replace")
    rows, errors = _invite_rows(text)
    if not rows:
        raise HTTPException(status_code=400, detail="Add at least one student email (one per line).")
    if len(rows) > institution_db.MAX_INVITES_PER_LIST:
        raise HTTPException(status_code=400, detail=f"Invite up to {institution_db.MAX_INVITES_PER_LIST} students at a time.")
    result = institution_db.invite_students(institution_id, rows, user_email)
    emailed = send_email.lower() in {"true", "1", "on", "yes"} and _email_configured() and bool(result["invited"])
    if emailed:
        background_tasks.add_task(_send_invites, record["name"], result["invited"], str(request.base_url).rstrip("/"))
    metrics.emit("institution_invited", user_email=user_email, invited=len(result["invited"]), updated=len(result["updated"]))
    return {**result, "errors": errors, "emailed": emailed, "email_configured": _email_configured()}


@app.post("/api/institutions/{institution_id}/students/update")
def institution_update_student(institution_id: int, payload: Annotated[dict, Body()],
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email, _ = require_institution_admin(job_agent_session, institution_id)
    enforce_limit("institution_invite", user_email)
    if not institution_db.update_student(institution_id, str(payload.get("email") or ""), batch=str(payload.get("batch") or ""),
                                         course=str(payload.get("course") or ""), specialisation=str(payload.get("specialisation") or "")):
        raise HTTPException(status_code=404, detail="Student not found.")
    return {"status": "saved"}


@app.post("/api/institutions/{institution_id}/students/remove")
def institution_remove_student(institution_id: int, payload: Annotated[dict, Body()],
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_institution_admin(job_agent_session, institution_id)
    email = str(payload.get("email") or "")
    if not institution_db.student(institution_id, email, active_only=False):
        raise HTTPException(status_code=404, detail="Student not found.")
    institution_db.remove_member(institution_id, email)
    return {"status": "removed"}


def _report_filters(batch: str, course: str, specialisation: str) -> dict[str, str]:
    return {"batch": batch[:40], "course": course[:60], "specialisation": specialisation[:60]}


@app.get("/api/institutions/{institution_id}/report")
def institution_report_json(
    institution_id: int,
    batch: str = "", course: str = "", specialisation: str = "", group_by: str = "batch",
    inactive_days: int = Query(default=7, ge=1, le=365),
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    from . import institution_report

    require_institution_admin(job_agent_session, institution_id)
    return institution_report.build(institution_id, _profile_for_user, filters=_report_filters(batch, course, specialisation),
                                    group_by=group_by, inactive_days=inactive_days)


@app.get("/api/institutions/{institution_id}/report.{fmt}")
def institution_report_download(
    institution_id: int, fmt: str,
    batch: str = "", course: str = "", specialisation: str = "", group_by: str = "batch",
    inactive_days: int = Query(default=7, ge=1, le=365),
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> Response:
    from . import institution_report

    user_email, record = require_institution_admin(job_agent_session, institution_id)
    if fmt not in {"pdf", "xlsx"}:
        raise HTTPException(status_code=404, detail="Download as PDF or Excel.")
    report = institution_report.build(institution_id, _profile_for_user, filters=_report_filters(batch, course, specialisation),
                                      group_by=group_by, inactive_days=inactive_days)
    name = re.sub(r"[^A-Za-z0-9]+", "-", record["name"]).strip("-")[:40] or "institution"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if fmt == "pdf":
        content, media = institution_report.pdf(report, record["name"]), "application/pdf"
    else:
        content, media = institution_report.excel(report, record["name"]), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    metrics.emit("institution_report_downloaded", user_email=user_email, format=fmt, students=report["totals"]["students"])
    return Response(content, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="{name}-progress-{stamp}.{fmt}"', "Cache-Control": "no-store"})


@app.get("/api/institutions/{institution_id}/student")
def institution_student_detail(institution_id: int, email: str = "",
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    import time as _time

    from . import institution_db, institution_report, prep_db

    require_institution_admin(job_agent_session, institution_id)
    member = next((row for row in institution_db.students(institution_id, status="active") if row["user_email"] == normalize_email(email)), None)
    if not member:
        raise HTTPException(status_code=404, detail="This student has not accepted your invitation.")
    act = institution_db.activity([member["user_email"]]).get(member["user_email"], {})
    row = institution_report.student_row(member, _profile_for_user(member["user_email"]), act,
                                         institution_db.last_reminders(institution_id).get(member["user_email"]), _time.time())
    items = prep_db.outcomes(member["user_email"])
    return {**row, "outcome_items": [{**item, "ts": datetime.fromtimestamp(float(item["ts"]), tz=timezone.utc).isoformat()} for item in items]}


def _active_student_or_404(institution_id: int, email: str) -> str:
    from . import institution_db

    if not institution_db.student(institution_id, email):
        raise HTTPException(status_code=404, detail="This student has not accepted your invitation.")
    return normalize_email(email)


@app.post("/api/institutions/{institution_id}/outcomes")
def institution_add_outcome(institution_id: int, payload: Annotated[dict, Body()],
                            job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """The placement team records an offer or placement for a student. It is confirmed by definition."""
    from . import prep_db

    user_email, _ = require_institution_admin(job_agent_session, institution_id)
    enforce_limit("feedback", user_email)
    student_email = _active_student_or_404(institution_id, str(payload.get("email") or ""))
    kind = str(payload.get("kind") or "").strip().lower()
    company = " ".join(str(payload.get("company") or "").split())[:80]
    happened_on = str(payload.get("happened_on") or "")[:10]
    if kind not in prep_db.OUTCOME_KINDS:
        raise HTTPException(status_code=400, detail="Choose application, interview, offer or placed.")
    if not company:
        raise HTTPException(status_code=400, detail="Enter the company.")
    if happened_on and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", happened_on):
        raise HTTPException(status_code=400, detail="Use a date like 2026-12-28.")
    prep_db.add_outcome(student_email, kind=kind, company=company, role=" ".join(str(payload.get("role") or "").split())[:80],
                        happened_on=happened_on, note=str(payload.get("note") or "")[:300], entered_by="placement",
                        status="confirmed", confirmed_by=user_email)
    ops_db.audit(student_email, "outcome_added_by_placement_team", actor=user_email, detail={"kind": kind, "company": company})
    return {"status": "saved"}


@app.post("/api/institutions/{institution_id}/outcomes/{outcome_id}/status")
def institution_outcome_status(institution_id: int, outcome_id: int, payload: Annotated[dict, Body()],
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import prep_db

    user_email, _ = require_institution_admin(job_agent_session, institution_id)
    student_email = _active_student_or_404(institution_id, str(payload.get("email") or ""))
    status = str(payload.get("status") or "")
    if status not in prep_db.OUTCOME_STATUSES:
        raise HTTPException(status_code=400, detail="Status must be confirmed or unconfirmed.")
    if not prep_db.set_outcome_status(student_email, outcome_id, status, user_email):
        raise HTTPException(status_code=404, detail="Entry not found.")
    ops_db.audit(student_email, f"outcome_{status}", actor=user_email, detail={"id": outcome_id})
    return {"status": status}


@app.get("/api/institutions/{institution_id}/jds")
def institution_list_jds(institution_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_institution_admin(job_agent_session, institution_id)
    copies = institution_db.copies(institution_id)
    return {"items": [{
        "id": jd["id"], "company": jd.get("company") or "", "title": jd.get("title") or "", "batches": jd.get("batches") or [],
        "file_name": jd.get("file_name") or "", "shared_with": sum(1 for item in copies if item["institution_jd_id"] == jd["id"]),
        "created_at": datetime.fromtimestamp(float(jd["ts"]), tz=timezone.utc).isoformat(),
    } for jd in institution_db.shared_jds(institution_id)], "options": institution_db.batches(institution_id)}


@app.post("/api/institutions/{institution_id}/jds")
async def institution_share_jd(
    institution_id: int,
    background_tasks: BackgroundTasks,
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str, Form()] = "",
    company: Annotated[str, Form()] = "",
    title: Annotated[str, Form()] = "",
    batches: Annotated[str, Form()] = "",
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """Upload a job description once and share it with all students or chosen batches."""
    from . import institution_db
    from .job_prep import guess_company, guess_title

    user_email, _ = require_institution_admin(job_agent_session, institution_id)
    enforce_limit("institution_jd", user_email)
    description, file_name = await _read_job_description_input(file, text)
    if len(institution_db.shared_jds(institution_id)) >= institution_db.MAX_SHARED_JDS:
        raise HTTPException(status_code=409, detail=f"You can share up to {institution_db.MAX_SHARED_JDS} job descriptions. Delete an old one first.")
    try:
        chosen = [str(item)[:40] for item in json.loads(batches or "[]") if str(item).strip()]
    except (ValueError, TypeError):
        chosen = []
    jd_id = institution_db.save_shared_jd(
        institution_id, company=" ".join(company.split())[:80] or guess_company(description),
        title=" ".join(title.split())[:80] or guess_title(description), description=description, file_name=file_name,
        batches_=chosen, created_by=user_email,
    )
    targets = _jd_targets(institution_id, chosen)
    background_tasks.add_task(_share_jd_with_students, institution_id, jd_id, targets)
    metrics.emit("institution_jd_shared", user_email=user_email, students=len(targets), uploaded=bool(file_name))
    return {"id": jd_id, "students": len(targets)}


@app.delete("/api/institutions/{institution_id}/jds/{jd_id}")
def institution_delete_jd(institution_id: int, jd_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    require_institution_admin(job_agent_session, institution_id)
    if not institution_db.delete_shared_jd(institution_id, jd_id):
        raise HTTPException(status_code=404, detail="Job description not found.")
    return {"status": "deleted"}


def _send_reminders(institution_name: str, emails: list[str], message: str, base_url: str) -> None:
    for email in emails:
        _send_notice_email(email, f"A reminder from {institution_name}'s placement team",
                           f"{message}\n\nSign in at {base_url} to continue.")


@app.post("/api/institutions/{institution_id}/reminders")
def institution_send_reminders(institution_id: int, request: Request, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Remind chosen students. They see it on their dashboard; it is also emailed when email is set up."""
    import time as _time

    from . import institution_db

    user_email, record = require_institution_admin(job_agent_session, institution_id)
    enforce_limit("institution_reminder", user_email)
    message = " ".join(str(payload.get("message") or "").split())[:500] or DEFAULT_REMINDER
    active = {row["user_email"] for row in institution_db.students(institution_id, status="active")}
    wanted = [normalize_email(str(item)) for item in (payload.get("emails") or [])][:institution_db.MAX_INVITES_PER_LIST]
    last = institution_db.last_reminders(institution_id)
    now = _time.time()
    sent, recent = [], []
    for email in dict.fromkeys(wanted):
        if email not in active:
            continue
        if now - last.get(email, 0) < REMINDER_GAP_SECONDS:
            recent.append(email)
            continue
        sent.append(email)
    emailed = _email_configured()
    for email in sent:
        institution_db.add_reminder(institution_id, email, message, user_email, emailed)
    if emailed and sent:
        background_tasks.add_task(_send_reminders, record["name"], sent, message, str(request.base_url).rstrip("/"))
    metrics.emit("institution_reminders_sent", user_email=user_email, sent=len(sent), skipped=len(recent))
    return {"sent": len(sent), "skipped_recent": recent, "emailed": emailed}


# ---- the student's side
@app.get("/api/institution/membership")
def my_institution_membership(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    import time as _time

    from . import institution_db

    user_email = require_user(job_agent_session)
    items = [item for item in institution_db.memberships(user_email) if item["status"] in {"invited", "active"}]
    active = next((item for item in items if item["status"] == "active"), None)
    reminder = institution_db.latest_reminder_for(user_email, _time.time() - 14 * 24 * 60 * 60) if active else None
    return {
        "items": [{"id": item["institution_id"], "name": item["name"], "status": item["status"], "batch": item.get("batch") or "",
                   "course": item.get("course") or "", "specialisation": item.get("specialisation") or ""} for item in items],
        "shared": list(institution_db.SHARED_WITH_INSTITUTION),
        "not_shared": list(institution_db.NOT_SHARED),
        "reminder": {"from": reminder["name"], "message": reminder["message"],
                     "at": datetime.fromtimestamp(float(reminder["ts"]), tz=timezone.utc).isoformat()} if reminder else None,
    }


@app.post("/api/institution/membership/{institution_id}/respond")
def respond_to_institution(institution_id: int, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                           job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_user(job_agent_session)
    accept = bool(payload.get("accept"))
    try:
        result = institution_db.respond(user_email, institution_id, accept)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    ops_db.audit(user_email, "institution_sharing_started" if accept else "institution_invitation_declined",
                 detail={"institution": institution_id})
    if accept:
        member = institution_db.student(institution_id, user_email) or {}
        background_tasks.add_task(_share_existing_jds, institution_id, normalize_email(user_email), member.get("batch") or "")
    return result


@app.post("/api/institution/membership/{institution_id}/leave")
def leave_institution(institution_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import institution_db

    user_email = require_user(job_agent_session)
    if not institution_db.leave(user_email, institution_id):
        raise HTTPException(status_code=404, detail="You are not sharing with this institution.")
    ops_db.audit(user_email, "institution_sharing_stopped", detail={"institution": institution_id})
    return {"status": "left"}


# ------------------------------------------------------------ AI features (OpenAI gpt-6-luna, Perplexity)
AI_CONSENT_MESSAGE = "Turn on writing and review help on Privacy & my data first."


def _ai_ready(group: str, *, personal: bool, user_email: str) -> None:
    """Raise a clear error when an AI feature cannot run for this student."""
    if not llm_client.enabled_for(group):
        raise HTTPException(status_code=503, detail="This feature is not available yet.")
    if personal and not llm_client.consent_allows(user_email):
        raise HTTPException(status_code=428, detail=AI_CONSENT_MESSAGE)


@app.get("/api/ai-consent")
def get_ai_consent(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from .ai_search import research_provider

    user_email = require_user(job_agent_session)
    return {**ops_db.ai_consent_status(user_email), "available": llm_client.enabled_for(""),
            "company_research": bool(research_provider())}


@app.post("/api/ai-consent")
def set_ai_consent(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user_email = require_user(job_agent_session)
    given = bool(payload.get("given"))
    ops_db.set_ai_consent(user_email, given)
    ops_db.audit(user_email, "ai_consent_given" if given else "ai_consent_withdrawn")
    return ops_db.ai_consent_status(user_email)


def _job_for_ai(user_email: str, job_id: str, run_id: int | None) -> dict:
    job = _mock_test_job(user_email, str(job_id or "")[:300], run_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found. Open it from your job leads or job descriptions.")
    return job


@app.get("/api/company-research")
def company_research_endpoint(
    job_id: str = "", run_id: int | None = None, company: str = "", refresh: bool = False,
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    """News, funding, products, leadership and hiring trends for a lead's company (shared cache, 7 days)."""
    from .ai_search import company_research, research_provider

    user_email = require_user(job_agent_session)
    if not research_provider():
        raise HTTPException(status_code=503, detail="Company research is not set up on this server yet.")
    job = _job_for_ai(user_email, job_id, run_id) if job_id else {"company": company, "title": "", "location": ""}
    name = " ".join(str(job.get("company") or "").split())
    if not name or name.casefold() in {"confidential", "company confidential", "not disclosed"}:
        raise HTTPException(status_code=400, detail="This posting does not name the company.")
    enforce_limit("company_research", user_email)
    result = company_research(name, str(job.get("title") or ""), str(job.get("location") or ""), refresh=bool(refresh))
    if not result:
        raise HTTPException(status_code=502, detail="Company research is unavailable right now. Try again in a few minutes.")
    return result


_HOME_CITY = re.compile(r"\b([A-Z][A-Za-z .-]{2,30}),\s*(?:India|IN|[A-Z][a-z]+ Pradesh|West Bengal|Maharashtra|Karnataka|Haryana|Delhi|Tamil Nadu|Telangana|Gujarat|Kerala|Rajasthan|Odisha|Punjab|Bihar)\b")


def _cover_letter_inputs(user_email: str, job_id: str, run_id: int | None, job: dict) -> dict:
    """The job-specific resume for this role (as text) plus the original CV and the student's contact lines."""
    profile = _profile_for_user(user_email)
    _, cv_text = _candidate_evidence(user_email)
    if not cv_text.strip():
        raise HTTPException(status_code=409, detail="Upload your resume on Run & profile first.")
    tailored = _tailored_resume_text_for(user_email, job_id, run_id, job)
    home = _HOME_CITY.search(cv_text[:600])  # the city in the CV header, e.g. "Gurgaon, India"
    candidate = {"name": str(profile.get("name") or ""), "city": home.group(1).strip() if home else "",
                 "phone": str(profile.get("phone") or ""), "email": str(profile.get("email") or user_email),
                 "linkedin": str(profile.get("linkedin_profile_url") or "")}
    return {"cv_text": tailored or cv_text, "original_cv": cv_text, "candidate": candidate,
            "based_on": "tailored" if tailored else "cv"}


def _tailored_resume_text_for(user_email: str, job_id: str, run_id: int | None, job: dict) -> str:
    """Same content as the job-specific resume the student downloads for this job; "" when it cannot be built."""
    from .resume_builder import tailored_resume_text

    try:
        if str(job.get("portal") or "") == "jd":
            resume, report, config, _ = _jd_document_inputs(user_email)
        else:
            run = run_for_user(user_email, int(run_id)) if run_id else None
            if not run or not any(_mock_test_job_id(item) == job_id for item in (run.get("payload") or {}).get("jobs") or []):
                found = next((rid for rid, item in _mock_test_candidate_jobs(user_email) if rid and _mock_test_job_id(item) == job_id), None)
                run = run_for_user(user_email, int(found)) if found else None
            if not run:
                return ""
            resume, report, config, _ = _document_inputs(run.get("payload") or {})
        known = set(JobLead.__dataclass_fields__)
        lead = _job_from_payload({key: value for key, value in job.items() if key in known})
        return tailored_resume_text(resume, report, config.profile, lead)
    except Exception as exc:  # the original CV is used instead
        logging.getLogger(__name__).info("Tailored resume text unavailable for a cover letter (%s)", type(exc).__name__)
        return ""


@app.get("/api/cover-letters")
def get_cover_letter(job_id: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import ai_store

    user_email = require_user(job_agent_session)
    saved = ai_store.result(user_email, "cover_letter", str(job_id)[:300])
    return {"letter": saved, "ai": {**ops_db.ai_consent_status(user_email), "available": llm_client.enabled_for("resume")}}


def _write_cover_letter(user_email: str, payload: dict) -> dict:
    """Write and save a cover letter for one job from the job-specific resume and the student's notes."""
    from . import ai_store
    from .ai_search import company_research, research_provider
    from .ai_writing import TONES, cover_letter

    _ai_ready("resume", personal=True, user_email=user_email)
    enforce_limit("cover_letter", user_email)
    job_id = str(payload.get("job_id") or "")[:300]
    job = _job_for_ai(user_email, job_id, payload.get("run_id"))
    inputs = _cover_letter_inputs(user_email, job_id, payload.get("run_id"), job)
    tone = str(payload.get("tone") or "formal") if str(payload.get("tone") or "formal") in TONES else "formal"
    language = " ".join(str(payload.get("language") or "English").split())[:30] or "English"
    notes = str(payload.get("candidate_notes") or "").strip()[:3000]
    company_notes = str(payload.get("company_notes") or "").strip()[:3000]
    if payload.get("use_company_research") and not company_notes and research_provider():
        research = company_research(str(job.get("company") or ""), str(job.get("title") or ""), str(job.get("location") or ""))
        if research:
            facts = research["research"]
            company_notes = "\n".join([facts.get("summary", ""), *facts.get("products", [])[:3], *facts.get("recent_news", [])[:3]]).strip()[:3000]
    result = cover_letter(
        cv_text=inputs["cv_text"], job_description=str(job.get("description") or ""), company_name=str(job.get("company") or ""),
        job_title=str(job.get("title") or ""), hiring_manager=" ".join(str(payload.get("hiring_manager") or "").split())[:80],
        company_notes=company_notes, candidate_notes=notes, tone=tone, language=language, candidate=inputs["candidate"],
        extra_sources=(inputs["original_cv"],),
    )
    if not result:
        raise HTTPException(status_code=502, detail="The cover letter could not be written right now. Try again in a minute.")
    saved = {**result, "job_id": job_id, "job_title": job.get("title") or "", "company": job.get("company") or "",
             "based_on": inputs["based_on"],
             "hiring_manager": payload.get("hiring_manager") or "", "candidate_notes": notes, "company_notes": company_notes}
    ai_store.save_result(user_email, "cover_letter", job_id, saved)
    metrics.emit("cover_letter_written", user_email=user_email, words=result["word_count"], checks=len(result["checks"]))
    return saved


@app.post("/api/cover-letters")
def create_cover_letter(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Write a cover letter for one job from the student's CV and notes (Sameer's brief), then check it."""
    return _write_cover_letter(require_user(job_agent_session), payload)


def _cover_letter_file(text: str, company: str, file_format: str, owner_name: str = "") -> Response:
    from .cover_letter_pdf import docx_bytes, pdf_bytes

    parts = [owner_name, company or "cover-letter"]
    name = re.sub(r"[^A-Za-z0-9]+", "-", " ".join(part for part in parts if part)).strip("-")[:60] or "cover-letter"
    if file_format == "pdf":
        content, media, ext = pdf_bytes(text, f"Cover letter {company or ''}".strip()), "application/pdf", "pdf"
    else:
        content, media, ext = docx_bytes(text), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    return Response(content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{name}-cover-letter.{ext}"', "Cache-Control": "no-store"})


@app.get("/api/cover-letters/file")
def cover_letter_file(job_id: str = "", run_id: int | None = None, format: str = "pdf",
                      job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> Response:
    """The cover letter for one job as a PDF or Word file, next to the job's tailored resume.

    Uses the saved letter when it was written from the job-specific resume or edited by the
    student; otherwise writes one now (formal, English, with company facts when available).
    """
    from . import ai_store

    user_email = require_user(job_agent_session)
    job_id = str(job_id or "")[:300]
    if not job_id:
        raise HTTPException(status_code=400, detail="Choose a job first.")
    saved = ai_store.result(user_email, "cover_letter", job_id)
    if not saved or not (saved.get("based_on") == "tailored" or saved.get("edited")):
        saved = _write_cover_letter(user_email, {"job_id": job_id, "run_id": run_id, "use_company_research": True,
                                                 **({"tone": saved.get("tone"), "language": saved.get("language"),
                                                     "hiring_manager": saved.get("hiring_manager"),
                                                     "candidate_notes": saved.get("candidate_notes"),
                                                     "company_notes": saved.get("company_notes")} if saved else {})})
    owner = str(_profile_for_user(user_email).get("name") or "")
    return _cover_letter_file(str(saved.get("cover_letter") or ""), str(saved.get("company") or ""),
                              "pdf" if str(format).lower() == "pdf" else "docx", owner)


@app.post("/api/cover-letters/download")
def download_cover_letter(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> Response:
    """The letter as the student edited it, as a PDF or Word file. The edited text is also saved,
    so an email application for this job attaches the version the student approved."""
    from . import ai_store

    user_email = require_user(job_agent_session)
    text = str(payload.get("text") or "").strip()[:12000]
    if not text:
        raise HTTPException(status_code=400, detail="The letter is empty.")
    job_id = str(payload.get("job_id") or "")[:300]
    if job_id:
        saved = ai_store.result(user_email, "cover_letter", job_id)
        if saved and saved.get("cover_letter") != text:
            saved.pop("saved_at", None)
            ai_store.save_result(user_email, "cover_letter", job_id, {**saved, "cover_letter": text, "edited": True})
    owner = str(_profile_for_user(user_email).get("name") or "")
    return _cover_letter_file(text, str(payload.get("company") or ""), "pdf" if str(payload.get("format") or "docx").lower() == "pdf" else "docx", owner)


@app.post("/api/mock-tests/{test_id}/ai-review")
def mock_test_ai_review(test_id: int, refresh: bool = False, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """Why each wrong answer was wrong and a 7-day study plan, from the student's own test."""
    from . import ai_store
    from .ai_practice import mock_test_review
    from .db import mock_test_record

    user_email = require_user(job_agent_session)
    record = mock_test_record(user_email, test_id)
    if not record or record.get("status") != "completed":
        raise HTTPException(status_code=404, detail="Finish the test first.")
    saved = None if refresh else ai_store.result(user_email, "mock_test_review", str(test_id))
    if saved:
        return saved
    _ai_ready("practice", personal=True, user_email=user_email)
    enforce_limit("ai_review", user_email)
    review = mock_test_review(record)
    if not review:
        raise HTTPException(status_code=502, detail="The review is unavailable right now. Try again in a minute.")
    ai_store.save_result(user_email, "mock_test_review", str(test_id), review)
    return review


@app.get("/api/progress/coach")
def progress_coach_endpoint(refresh: bool = False, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """A coaching note from the student's own progress numbers (one a day unless refreshed)."""
    from . import ai_store
    from .ai_practice import progress_coach
    from .student_report import build_summary

    user_email = require_user(job_agent_session)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    saved = None if refresh else ai_store.result(user_email, "progress_coach", today)
    if saved:
        return saved
    _ai_ready("practice", personal=True, user_email=user_email)
    enforce_limit("ai_review", user_email)
    summary = build_summary(user_email, _profile_for_user(user_email))
    summary.pop("outcomes", None)  # company names of applications are not needed for coaching
    note = progress_coach(summary)
    if not note:
        raise HTTPException(status_code=502, detail="Your coach note is unavailable right now. Try again in a minute.")
    ai_store.save_result(user_email, "progress_coach", today, note)
    return note


# ------------------------------------------------------------ applications (what the student applied to)
def _application_view(row: dict) -> dict:
    return {"job_id": row.get("job_id") or "", "company": row.get("company") or "", "role": row.get("role") or "",
            "status": row.get("status") or "unconfirmed", "applied_on": row.get("happened_on") or "",
            "via": row.get("applied_via") or "portal", "job_url": row.get("job_url") or ""}


@app.get("/api/applications")
def list_applications(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import prep_db

    user_email = require_user(job_agent_session)
    queued = [item for item in ops_db.outbox_items(user_email, statuses=("pending_approval", "scheduled", "sending"), limit=100)]
    return {"items": [_application_view(row) for row in prep_db.applications(user_email)],
            "waiting": [{"job_id": item.get("job_key") or "", "company": item.get("company") or "", "role": item.get("title") or "",
                         "status": item.get("status")} for item in queued]}


@app.post("/api/applications")
def mark_applied(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """The student applied on the job's own page (with the job-specific resume) and records it."""
    from . import prep_db

    user_email = require_user(job_agent_session)
    enforce_limit("feedback", user_email)
    job_id = str(payload.get("job_id") or "")[:300]
    job = _job_for_ai(user_email, job_id, payload.get("run_id"))
    result = prep_db.record_application(user_email, job_id=job_id, company=str(job.get("company") or ""), role=str(job.get("title") or ""),
                                        job_url=str(job.get("url") or ""), via="portal")
    if result["created"]:
        metrics.emit("application_marked", user_email=user_email, portal=str(job.get("portal") or ""))
    return list_applications(job_agent_session)


@app.delete("/api/applications")
def unmark_applied(job_id: str = "", job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import prep_db

    user_email = require_user(job_agent_session)
    if not prep_db.remove_application(user_email, job_id):
        raise HTTPException(status_code=404, detail="Only applications you marked yourself can be removed.")
    return list_applications(job_agent_session)


@app.get("/api/progress/summary")
def progress_summary(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """The student's own summary: profile completion, first vs latest scores, applications and offers."""
    from .student_report import build_summary

    user_email = require_user(job_agent_session)
    return build_summary(user_email, _profile_for_user(user_email))


@app.post("/api/progress/outcomes")
def add_progress_outcome(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    """A student records an application, interview call, offer or placement. It stays unconfirmed
    until the placement team confirms it."""
    from . import prep_db
    from .student_report import outcome_summary

    user_email = require_user(job_agent_session)
    enforce_limit("feedback", user_email)
    kind = str(payload.get("kind") or "").strip().lower()
    company = " ".join(str(payload.get("company") or "").split())[:80]
    if kind not in prep_db.OUTCOME_KINDS:
        raise HTTPException(status_code=400, detail="Choose application, interview, offer or placed.")
    if not company:
        raise HTTPException(status_code=400, detail="Enter the company.")
    happened_on = str(payload.get("happened_on") or "")[:10]
    if happened_on and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", happened_on):
        raise HTTPException(status_code=400, detail="Use a date like 2026-12-28.")
    prep_db.add_outcome(user_email, kind=kind, company=company, role=" ".join(str(payload.get("role") or "").split())[:80],
                        happened_on=happened_on, note=str(payload.get("note") or "")[:300])
    metrics.emit("career_outcome_added", user_email=user_email, kind=kind)
    return outcome_summary(user_email)


@app.delete("/api/progress/outcomes/{item_id}")
def remove_progress_outcome(item_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    from . import prep_db
    from .student_report import outcome_summary

    user_email = require_user(job_agent_session)
    if not prep_db.delete_outcome(user_email, item_id):
        raise HTTPException(status_code=404, detail="Entry not found.")
    return outcome_summary(user_email)


@app.get("/api/progress/report")
def progress_report(
    period: str = Query(default="weekly"),
    job_id: str = Query(default=""),
    tz: str = Query(default="Asia/Kolkata"),
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    """Daily or weekly Mock Test and Mock Interview report, optionally for one job."""
    from .progress_reports import PERIODS, build_report

    user_email = require_user(job_agent_session)
    if period not in PERIODS:
        raise HTTPException(status_code=400, detail="Period must be daily or weekly.")
    return build_report(user_email, period=period, job_id=job_id.strip().lower()[:300], tz=tz[:64])


@app.get("/privacy", response_class=HTMLResponse)
def privacy_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    from .pages import privacy_page as render

    user_email = current_user_email(job_agent_session) or ""
    return _localized(render(user_email, privacy.PURPOSE, privacy.retention_days(), privacy.CONSENT_VERSION, is_admin=access.is_admin(user_email)), jha_lang)


@app.post("/api/run")
async def run_now(
    background_tasks: BackgroundTasks,
    request: Request,
    resume: Annotated[UploadFile | None, File()] = None,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    name: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "",
    phone: Annotated[str, Form()] = "",
    linkedin_profile_url: Annotated[str, Form()] = "",
    naukri_profile_url: Annotated[str, Form()] = "",
    target_roles: Annotated[str, Form()] = "",
    locations: Annotated[str, Form()] = "",
    skills: Annotated[str, Form()] = "",
    experience_years: Annotated[str, Form()] = "",
    job_description: Annotated[str, Form()] = "",
    job_area: Annotated[str, Form()] = "",
    job_area_other: Annotated[str, Form()] = "",
    application_mode: Annotated[str, Form()] = "draft",
    max_jobs_per_portal: Annotated[int, Form()] = 15,
    daily_at: Annotated[str, Form()] = "",
    daily_timezone: Annotated[str, Form()] = SCHEDULE_TIMEZONE,
    start_daily: Annotated[bool, Form()] = False,
    consent: Annotated[bool, Form()] = False,
) -> dict:
    user_email = require_user(job_agent_session)
    _require_consent(user_email, consent)
    years = _require_profile_fields(name=name, phone=phone, target_roles=target_roles, locations=locations,
                                    skills=skills, experience_years=experience_years, max_jobs_per_portal=max_jobs_per_portal)
    enforce_limit("run", user_email)
    stored_resume = await resolve_resume(resume, user_email)
    _require_own_resume(stored_resume, user_email, name, email)
    config = _config_for_user(user_email, build_config_from_form(
        name=name,
        email=_contact_email(email, user_email),
        phone=phone,
        linkedin_profile_url=linkedin_profile_url,
        naukri_profile_url=naukri_profile_url,
        target_roles=target_roles,
        locations=locations,
        skills=skills,
        experience_years=years,
        job_description=job_description,
        job_area=job_area_other if job_area == "Other" and job_area_other.strip() else job_area,
        application_mode=application_mode,
        max_jobs_per_portal=max_jobs_per_portal,
    ))
    _save_profile(user_email, config, stored_resume)
    try:
        # The agent does blocking network and CPU work. Running it in the thread
        # pool keeps this async endpoint from freezing every other request
        # (login, dashboards, other users) on the same worker while it runs.
        # Some partner APIs (Careerjet) require the searching user's IP and
        # browser. The context variable is copied into the worker threads.
        REQUEST_CONTEXT.set(_request_context(request))
        result = await run_in_threadpool(run_agent, str(stored_resume.local_path), config, trigger="manual", user_email=user_email,
                                         resume_uri=stored_resume.uri)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if stored_resume.uri:
        result["resume_uri"] = stored_resume.uri
    if start_daily:
        if not daily_at:
            raise HTTPException(status_code=400, detail="Daily time is required when scheduling is enabled.")
        user_scheduler = schedulers.get_or_create(user_email)
        background_tasks.add_task(
            user_scheduler.start,
            str(stored_resume.local_path),
            config,
            daily_at,
            user_email,
            SCHEDULE_TIMEZONE,
            stored_resume.uri,
        )
        result["scheduler"] = {"running": True, "daily_at": daily_at, "timezone": SCHEDULE_TIMEZONE}
    return result


@app.post("/api/scheduler/start")
async def start_scheduler(
    resume: Annotated[UploadFile | None, File()] = None,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    name: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "",
    phone: Annotated[str, Form()] = "",
    linkedin_profile_url: Annotated[str, Form()] = "",
    naukri_profile_url: Annotated[str, Form()] = "",
    target_roles: Annotated[str, Form()] = "",
    locations: Annotated[str, Form()] = "",
    skills: Annotated[str, Form()] = "",
    experience_years: Annotated[str, Form()] = "",
    job_description: Annotated[str, Form()] = "",
    job_area: Annotated[str, Form()] = "",
    job_area_other: Annotated[str, Form()] = "",
    application_mode: Annotated[str, Form()] = "draft",
    max_jobs_per_portal: Annotated[int, Form()] = 15,
    daily_at: Annotated[str, Form()] = "",
    daily_timezone: Annotated[str, Form()] = SCHEDULE_TIMEZONE,
    consent: Annotated[bool, Form()] = False,
) -> dict:
    user_email = require_user(job_agent_session)
    if not daily_at:
        raise HTTPException(status_code=400, detail="Daily time is required to schedule the agent.")
    _require_consent(user_email, consent)
    years = _require_profile_fields(name=name, phone=phone, target_roles=target_roles, locations=locations,
                                    skills=skills, experience_years=experience_years, max_jobs_per_portal=max_jobs_per_portal)
    enforce_limit("schedule", user_email)
    stored_resume = await resolve_resume(resume, user_email)
    _require_own_resume(stored_resume, user_email, name, email)
    config = _config_for_user(user_email, build_config_from_form(
        name=name,
        email=_contact_email(email, user_email),
        phone=phone,
        linkedin_profile_url=linkedin_profile_url,
        naukri_profile_url=naukri_profile_url,
        target_roles=target_roles,
        locations=locations,
        skills=skills,
        experience_years=years,
        job_description=job_description,
        job_area=job_area_other if job_area == "Other" and job_area_other.strip() else job_area,
        application_mode=application_mode,
        max_jobs_per_portal=max_jobs_per_portal,
    ))
    _save_profile(user_email, config, stored_resume)
    scheduler = schedulers.get_or_create(user_email)
    scheduler.start(
        str(stored_resume.local_path),
        config,
        daily_at,
        user_email,
        timezone_name=SCHEDULE_TIMEZONE,
        resume_uri=stored_resume.uri,
    )
    return {"status": "scheduled", "scheduler": scheduler.snapshot()}


@app.post("/api/scheduler/stop")
def stop_scheduler(job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> dict:
    user_email = require_user(job_agent_session)
    disable_schedule(user_email)
    if uses_eventbridge_scheduler():
        delete_user_schedule(user_email)
    return schedulers.stop(user_email)


PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9 ()\-]{5,20}$")


def _require_profile_fields(
    *, name: str, phone: str, target_roles: str, locations: str, skills: str, experience_years: str, max_jobs_per_portal: int,
) -> float:
    """Server-side twin of the form's required fields (marked * in the UI).

    LinkedIn URL, Naukri URL and the job description stay optional. Returns
    the experience in years. The browser checks first; this stops scripted
    or stale clients from running with an incomplete profile.
    """
    missing = [label for label, value in (
        ("Name", name), ("Phone", phone), ("Target roles", target_roles), ("Locations", locations),
        ("Skills", skills), ("Experience (years)", experience_years),
    ) if not str(value or "").strip()]
    if missing:
        raise HTTPException(status_code=422, detail="Please fill in the required fields: " + ", ".join(missing) + ".")
    digits = re.sub(r"\D", "", phone)
    if not PHONE_PATTERN.match(phone.strip()) or not 7 <= len(digits) <= 15:
        raise HTTPException(status_code=422, detail="Enter a valid phone number (7 to 15 digits, for example +91 98765 43210).")
    try:
        years = float(experience_years)
    except ValueError:
        raise HTTPException(status_code=422, detail="Experience (years) must be a number from 0 to 50.") from None
    if not 0 <= years <= 50:
        raise HTTPException(status_code=422, detail="Experience (years) must be a number from 0 to 50.")
    if not 1 <= max_jobs_per_portal <= 50:
        raise HTTPException(status_code=422, detail="Max jobs per source must be from 1 to 50.")
    return years


def _require_own_resume(stored_resume: StoredObject, user_email: str, name: str, email: str) -> None:
    """Students and teachers run the agent only with their own resume (name and email match the account)."""
    from . import own_resume

    try:
        own_resume.check(stored_resume.local_path, user_email, typed_name=name, typed_email=email)
    except ValueError as exc:
        metrics.emit("run_refused_not_own_resume", user_email=user_email)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _require_consent(user_email: str, consent_given: bool) -> None:
    """DPDP: process a resume only after the user accepted the current privacy notice."""
    if not REQUIRE_CONSENT or privacy.has_consent(user_email):
        return
    if consent_given:
        privacy.give_consent(user_email)
        return
    raise HTTPException(status_code=403, detail="Please accept the privacy notice before uploading or processing your resume.")


def run_agent(resume_path: str, config: AppConfig, trigger: str = "manual", user_email: str = "", resume_uri: str = "") -> dict:
    started = time.monotonic()
    start_run_budget(user_email)
    agent = JobHuntingAgent(config)
    try:
        report, jobs, results, improved_resume = agent.run(resume_path, build_documents=not bool(user_email))
    except Exception as exc:
        metrics.emit("run_failed", user_email=user_email, trigger=trigger, error=type(exc).__name__,
                     duration_s=round(time.monotonic() - started, 2))
        raise
    application_summary = _application_summary(results)
    generated_at = datetime.now().isoformat(timespec="seconds")
    improved_resume = _publish_improved_resume(improved_resume, user_email or config.profile.email or "anonymous", generated_at)
    result = {
        "ats_report": asdict(report),
        "jobs": [asdict(job) for job in jobs],
        "applications": [_application_payload(result) for result in results],
        "application_summary": application_summary,
        "output_dir": str(Path(config.application.data_dir).resolve()),
        "generated_at": generated_at,
        "trigger": trigger,
        "timings": dict(agent.timings),
        "improved_resume": improved_resume,
        "_config_snapshot": {
            "profile": asdict(config.profile),
            "application": asdict(config.application),
        },
        # The form's details and resume for this run, for Run history ("Use these details").
        "_search_profile": {
            "config": _config_payload(config),
            "resume_path": str(resume_path),
            "resume_uri": resume_uri,
            "resume_name": _resume_display_name(resume_path),
        },
        "portal_submission_note": (
            "Portal applications are prepared as drafts or recruiter emails. "
            "Authenticated LinkedIn/Naukri submission remains adapter-gated because those portals can require login, CAPTCHA, OTP, and screening answers."
        ),
    }
    if not user_email:
        artifact_uris = mirror_artifacts(config.application.data_dir, config.profile.email or "anonymous", result["generated_at"])
        if artifact_uris:
            result["artifact_uris"] = artifact_uris
    if user_email:
        if not result["jobs"] and agent.timings.get("search_health", "ok") != "ok":
            # The job sites did not answer; point the user at their last leads
            # instead of leaving them with an empty page.
            previous = _previous_leads(user_email)
            if previous:
                result["previous_leads"] = previous
        result["new_since_last_run"] = _new_since_last_run(user_email, result["jobs"], config.profile)
        run_id = record_run(user_email, result)
        from . import own_resume

        # Only runs with the account's own resume count towards readiness.
        db_mark_own_resume(run_id, own_resume.is_own(resume_path, user_email, typed_name=config.profile.name,
                                                     typed_email=config.profile.email))
        if trigger == "manual":
            set_active_run(user_email, run_id)
        _record_resume_baseline(user_email, report.score)
        result["run_id"] = run_id
        saved_profile = user_profile(user_email) or {}
        queued = approvals.queue_applications(
            user_email, run_id, result["applications"],
            resume_path=resume_path, resume_uri=str(saved_profile.get("resume_uri") or ""),
        )
        result["approvals_queued"] = queued
        _submit_document_task(f"base:{run_id}", _prepare_base_document, user_email, run_id)
        metrics.run_completed(user_email, result, duration_s=time.monotonic() - started)
        return _client_run_payload(result, run_id)
    return result


def _resume_display_name(resume_path: str) -> str:
    """The uploaded file's name without the time prefix the upload adds."""
    return re.sub(r"^\d{14}-", "", Path(str(resume_path or "")).name)


def _same_candidate(run: dict, profile: CandidateProfile | None) -> bool:
    """Whether an earlier run was for the same person (email, else name)."""
    if profile is None:
        return True
    summary = run.get("profile_summary") or {}
    if isinstance(summary, str):
        try:
            summary = json.loads(summary) if summary else {}
        except ValueError:
            summary = {}
    if not summary:
        summary = ((run.get("payload") or {}).get("_config_snapshot") or {}).get("profile") or {}
    email, name = str(summary.get("email") or "").casefold(), " ".join(str(summary.get("name") or "").split()).casefold()
    if email and profile.email:
        return email == profile.email.casefold()
    return bool(name) and name == " ".join(profile.name.split()).casefold()


def _new_since_last_run(user_email: str, jobs: list[dict], profile: CandidateProfile | None = None) -> dict:
    """How many of this run's leads the same person's previous run with leads did not have (by posting link or id)."""
    def key(job: dict) -> str:
        return str(job.get("url") or f"{job.get('portal')}:{job.get('source_id')}").strip().lower()

    for run in latest_runs(user_email, limit=10):
        if not _same_candidate(run, profile):
            continue
        earlier = (run.get("payload") or {}).get("jobs") or []
        if earlier:
            seen = {key(job) for job in earlier if isinstance(job, dict)}
            fresh = [job for job in jobs if key(job) not in seen]
            return {"jobs": len(fresh), "strong": sum(int(job.get("match_score") or 0) >= 70 for job in fresh),
                    "compared_with": run.get("generated_at") or ""}
    return {"jobs": len(jobs), "strong": sum(int(job.get("match_score") or 0) >= 70 for job in jobs), "compared_with": ""}


def _record_resume_baseline(user_email: str, score: object) -> None:
    """Keep the student's first ATS score, so the report can show before and after."""
    _record_baseline(user_email, "resume_score", score, "first run")


def _record_baseline(user_email: str, metric: str, value: object, source: str) -> None:
    """Starting scores are saved from day one; only the first of each kind is kept."""
    from . import prep_db

    try:
        prep_db.record_baseline(user_email, metric, float(value or 0), source)
    except Exception:  # never fail a run, test or interview over the report's baseline
        pass


def _previous_leads(user_email: str) -> dict | None:
    """The newest earlier run that has job leads: id, date and count."""
    for run in latest_runs(user_email, limit=10):
        count = int(run.get("job_count") or len((run.get("payload") or {}).get("jobs") or []))
        if count:
            return {"run_id": int(run["id"]), "generated_at": str(run.get("generated_at") or ""), "count": count}
    return None


def run_scheduled_user(user_email: str) -> dict:
    saved = schedule_for_user(user_email)
    if not saved or not saved.get("active"):
        return {"status": "skipped", "reason": "schedule_inactive"}
    resume_path = saved.get("resume_path") or ""
    if not Path(resume_path).exists() and saved.get("resume_uri"):
        resume_path = str(download_file(saved["resume_uri"], _user_upload_dir(user_email)))
    try:
        result = run_agent(
            resume_path,
            _config_from_payload(saved["config_payload"]),
            trigger="scheduled",
            user_email=user_email,
            resume_uri=str(saved.get("resume_uri") or ""),
        )
    except Exception as exc:
        update_schedule_status(user_email, last_error=str(exc))
        raise
    hour, minute = _parse_hhmm(saved["daily_at"])
    next_run = _next_run_time(hour, minute, _timezone(saved.get("timezone") or SCHEDULE_TIMEZONE))
    update_schedule_status(
        user_email,
        next_run_at=next_run.isoformat(timespec="minutes"),
        last_run_at=result["generated_at"],
        last_error="",
        last_result=result,
    )
    return result


@app.get("/api/runs/{run_id}/resume-status")
def resume_status(
    run_id: int,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    improved = (run.get("payload") or {}).get("improved_resume") or {}
    ready = {
        str(item.get("artifact_id")): {"status": "ready", "validation": item.get("validation", {}), "change_summary": item.get("change_summary", {})}
        for item in improved.get("tailored_resumes", []) if isinstance(item, dict)
    }
    ready.update(improved.get("tailored_statuses") or {})
    return {
        "base": {
            "status": improved.get("status", "preparing"),
            "validation": improved.get("validation", {}),
            "error": improved.get("error", ""),
        },
        "tailored": ready,
        "templates": _template_statuses(improved),
        "template": _run_template(run.get("payload") or {}),
        "preferred_template": _run_template(run.get("payload") or {}, for_tailored=True),
    }


@app.post("/api/runs/{run_id}/tailored-resumes/{artifact_id}/prepare")
def prepare_tailored_resume(
    run_id: int,
    artifact_id: str,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    enforce_limit("tailored_resume", user_email)
    payload = run.get("payload") or {}
    job = next((item for item in payload.get("jobs", []) if item.get("tailored_resume_id") == artifact_id), None)
    if not job:
        raise HTTPException(status_code=404, detail="Tailored resume is not part of this run.")
    improved = payload.get("improved_resume") or {}
    if any(item.get("artifact_id") == artifact_id for item in improved.get("tailored_resumes", []) if isinstance(item, dict)):
        return {"status": "ready", "artifact_id": artifact_id}

    def mark_preparing(current: dict) -> dict:
        current_improved = dict(current.get("improved_resume") or {})
        statuses = dict(current_improved.get("tailored_statuses") or {})
        statuses[artifact_id] = {"status": "preparing"}
        current_improved["tailored_statuses"] = statuses
        current["improved_resume"] = current_improved
        return current

    mutate_run_payload(user_email, run_id, mark_preparing)
    _submit_document_task(f"tailored:{run_id}:{artifact_id}", _prepare_tailored_document, user_email, run_id, artifact_id)
    return {"status": "preparing", "artifact_id": artifact_id}


def _ensure_tailored_resume(user_email: str, run_id: int | None, job_key: str) -> str:
    """Start the job-specific resume for a job if it is not ready (used before an email application goes out)."""
    run = run_for_user(user_email, int(run_id)) if run_id else None
    payload = (run or {}).get("payload") or {}
    job = next((item for item in payload.get("jobs", []) if _mock_test_job_id(item) == job_key and item.get("tailored_resume_id")), None)
    if not job:
        return "unavailable"
    artifact_id = str(job["tailored_resume_id"])
    if any(item.get("artifact_id") == artifact_id for item in (payload.get("improved_resume") or {}).get("tailored_resumes", []) if isinstance(item, dict)):
        return "ready"

    def mark_preparing(current: dict) -> dict:
        current_improved = dict(current.get("improved_resume") or {})
        statuses = dict(current_improved.get("tailored_statuses") or {})
        if (statuses.get(artifact_id) or {}).get("status") != "preparing":
            statuses[artifact_id] = {"status": "preparing"}
        current_improved["tailored_statuses"] = statuses
        current["improved_resume"] = current_improved
        return current

    mutate_run_payload(user_email, int(run_id), mark_preparing)
    _submit_document_task(f"tailored:{run_id}:{artifact_id}", _prepare_tailored_document, user_email, int(run_id), artifact_id)
    return "preparing"


def _run_template(payload: dict, *, for_tailored: bool = False) -> str:
    """The run's ATS template: the user's choice for tailored resumes, else the agent's pick."""
    from .resume_templates import DEFAULT_TEMPLATE, is_template

    improved = payload.get("improved_resume") or {}
    candidates = (improved.get("preferred_template"), improved.get("template")) if for_tailored else (improved.get("template"),)
    return next((str(value) for value in candidates if is_template(value)), DEFAULT_TEMPLATE)


def _template_statuses(improved: dict) -> dict:
    """Status of every template for this run; the base resume counts as its template."""
    statuses: dict[str, dict] = {}
    base_template = improved.get("template")
    if base_template and improved.get("status") == "ready":
        validation = improved.get("validation") or {}
        statuses[str(base_template)] = {"status": "ready", "passed": bool(validation.get("passed")), "page_count": validation.get("page_count"), "base": True}
    for key, artifact in (improved.get("template_resumes") or {}).items():
        validation = (artifact or {}).get("validation") or {}
        statuses[key] = {"status": "ready", "passed": bool(validation.get("passed")), "page_count": validation.get("page_count")}
    for key, status in (improved.get("template_statuses") or {}).items():
        if status.get("status") != "ready" and key not in statuses:
            statuses[key] = status
    return statuses


def _template_artifact(improved: dict, template: str) -> dict | None:
    if improved.get("template") == template and improved.get("status") == "ready":
        return improved
    artifact = (improved.get("template_resumes") or {}).get(template)
    return artifact if isinstance(artifact, dict) else None


@app.get("/api/resume-templates")
def resume_templates(
    run_id: Annotated[int, Query()] = 0,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """The ATS templates, with the agent's recommendation for this run or profile."""
    from .resume_templates import catalog, recommend_template

    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id) if run_id else None
    improved = ((run or {}).get("payload") or {}).get("improved_resume") or {}
    recommended, reason = improved.get("recommended_template"), improved.get("template_reason", "")
    if not recommended:
        profile = _profile_for_user(user_email)
        recommended, reason = recommend_template(float(profile.get("experience_years") or 0))
    return {
        "templates": catalog(str(recommended), str(reason)),
        "recommended": recommended,
        "statuses": _template_statuses(improved) if run else {},
        "preferred_template": _run_template((run or {}).get("payload") or {}, for_tailored=True) if run else recommended,
    }


@app.post("/api/runs/{run_id}/resume-templates/{template}/prepare")
def prepare_template_resume(
    run_id: int,
    template: str,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    from .resume_templates import is_template

    user_email = require_user(job_agent_session)
    template = template.strip().lower()
    if not is_template(template):
        raise HTTPException(status_code=404, detail="Unknown resume template.")
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    improved = (run.get("payload") or {}).get("improved_resume") or {}
    if _template_artifact(improved, template):
        return {"status": "ready", "template": template}
    enforce_limit("tailored_resume", user_email)

    def mark_preparing(current: dict) -> dict:
        current_improved = dict(current.get("improved_resume") or {})
        statuses = dict(current_improved.get("template_statuses") or {})
        statuses[template] = {"status": "preparing"}
        current_improved["template_statuses"] = statuses
        current["improved_resume"] = current_improved
        return current

    mutate_run_payload(user_email, run_id, mark_preparing)
    _submit_document_task(f"template:{run_id}:{template}", _prepare_template_document, user_email, run_id, template)
    return {"status": "preparing", "template": template}


@app.post("/api/runs/{run_id}/resume-template")
def choose_resume_template(
    run_id: int,
    payload: Annotated[dict, Body()],
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict:
    """Use this template for the tailored resumes prepared from now on."""
    from .resume_templates import get_template, is_template

    user_email = require_user(job_agent_session)
    template = str(payload.get("template") or "").strip().lower()
    if not is_template(template):
        raise HTTPException(status_code=400, detail="Unknown resume template.")
    if not run_for_user(user_email, run_id):
        raise HTTPException(status_code=404, detail="Run not found.")

    def choose(current: dict) -> dict:
        improved = dict(current.get("improved_resume") or {})
        improved["preferred_template"] = template
        current["improved_resume"] = improved
        return current

    mutate_run_payload(user_email, run_id, choose)
    metrics.emit("resume_template_chosen", user_email=user_email, template=template)
    return {"preferred_template": template, "name": get_template(template).name}


@app.get("/api/runs/{run_id}/resume-templates/{template}/{file_format}")
def download_template_resume(
    run_id: int,
    template: str,
    file_format: str,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    artifact = _template_artifact((run.get("payload") or {}).get("improved_resume") or {}, template.strip().lower())
    if not artifact:
        raise HTTPException(status_code=404, detail="Prepare this template first.")
    if file_format.casefold() == "preview":
        pages = ((artifact.get("validation") or {}).get("rendered_pages") or [])
        preview = Path(str(pages[0])) if pages else None
        if preview and preview.is_file():
            return FileResponse(preview, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})
        raise HTTPException(status_code=404, detail="Preview is not available.")
    return _resume_file_response(artifact, file_format)


@app.get("/api/runs/{run_id}/improved-resume")
def download_improved_resume(
    run_id: int,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    payload = run.get("payload") or {}
    improved = payload.get("improved_resume") or {}
    return _resume_file_response(improved, "docx")


@app.get("/api/runs/{run_id}/improved-resume.pdf")
def download_improved_resume_pdf(
    run_id: int,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    improved = (run.get("payload") or {}).get("improved_resume") or {}
    return _resume_file_response(improved, "pdf")


@app.get("/api/runs/{run_id}/tailored-resumes/{artifact_id}/{file_format}")
def download_tailored_resume(
    run_id: int,
    artifact_id: str,
    file_format: str,
    job_agent_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    user_email = require_user(job_agent_session)
    run = run_for_user(user_email, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    improved = (run.get("payload") or {}).get("improved_resume") or {}
    artifact = next(
        (
            item
            for item in improved.get("tailored_resumes", [])
            if isinstance(item, dict) and str(item.get("artifact_id")) == artifact_id
        ),
        None,
    )
    if not artifact:
        raise HTTPException(status_code=404, detail="Tailored resume artifact is not available for this run.")
    return _resume_file_response(artifact, file_format)


def _resume_file_response(artifact: dict, file_format: str):
    normalized_format = file_format.casefold()
    if normalized_format not in {"docx", "pdf"}:
        raise HTTPException(status_code=400, detail="Resume format must be docx or pdf.")
    uri = str(artifact.get(f"{normalized_format}_uri") or "")
    if uri:
        signed_url = presigned_download_url(uri)
        if signed_url:
            return RedirectResponse(signed_url, status_code=303)
    path = Path(str(artifact.get(f"{normalized_format}_path") or ""))
    if path.exists() and path.is_file():
        media_type = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            if normalized_format == "docx"
            else "application/pdf"
        )
        return FileResponse(path, media_type=media_type, filename=path.name)
    raise HTTPException(status_code=404, detail="Resume artifact is not available for this run.")


def _submit_document_task(key: str, function, *args) -> bool:
    """Run a document job in the background, as the student it belongs to (args start with their email)."""
    owner = args[0] if args and isinstance(args[0], str) and "@" in args[0] else ""
    with _document_tasks_lock:
        if key in _document_tasks:
            return False
        _document_tasks.add(key)
    # Same user context in the worker thread (AI consent and spend caps follow the student).
    context = contextvars.copy_context()
    if owner:
        context.run(llm_client.CURRENT_USER.set, owner)
    future = DOCUMENT_EXECUTOR.submit(context.run, function, *args)
    future.add_done_callback(lambda _: _finish_document_task(key))
    return True


def _finish_document_task(key: str) -> None:
    with _document_tasks_lock:
        _document_tasks.discard(key)


def _prepare_base_document(user_email: str, run_id: int) -> None:
    try:
        run = run_for_user(user_email, run_id)
        if not run:
            return
        payload = run.get("payload") or {}
        resume, report, config, resume_hash = _document_inputs(payload)
        template = _run_template(payload)
        key = document_cache_key(resume_hash, config.profile, config.application.resume_page_target, template=template)
        artifact, _ = cached_document(
            config.application.data_dir,
            key,
            lambda output: write_base_resume(
                resume, report, config.profile, output,
                page_target=config.application.resume_page_target, template=template,
            ),
        )
        artifact = _publish_document_artifact(
            artifact, user_email, str(payload.get("generated_at") or run_id), "base"
        )

        def complete(current: dict) -> dict:
            previous = current.get("improved_resume") or {}
            current["improved_resume"] = {
                **previous, **artifact, "artifact_id": "base", "status": "ready",
                "tailored_resumes": previous.get("tailored_resumes", []),
            }
            return current

        mutate_run_payload(user_email, run_id, complete)
        _emit_document_ready(user_email, "base", artifact)
    except Exception as exc:
        _mark_document_failure(user_email, run_id, "base", str(exc))


def _prepare_template_document(user_email: str, run_id: int, template: str) -> None:
    """The run's ATS resume in another template, with the same checks as the base resume."""
    try:
        run = run_for_user(user_email, run_id)
        if not run:
            return
        payload = run.get("payload") or {}
        resume, report, config, resume_hash = _document_inputs(payload)
        key = document_cache_key(resume_hash, config.profile, config.application.resume_page_target, template=template)
        artifact, _ = cached_document(
            config.application.data_dir,
            key,
            lambda output: write_base_resume(
                resume, report, config.profile, output,
                page_target=config.application.resume_page_target, template=template,
            ),
        )
        artifact = _publish_document_artifact(
            artifact, user_email, str(payload.get("generated_at") or run_id), f"templates/{template}"
        )

        def complete(current: dict) -> dict:
            improved = dict(current.get("improved_resume") or {})
            artifacts = dict(improved.get("template_resumes") or {})
            artifacts[template] = artifact
            statuses = dict(improved.get("template_statuses") or {})
            statuses[template] = {"status": "ready"}
            improved.update({"template_resumes": artifacts, "template_statuses": statuses})
            current["improved_resume"] = improved
            return current

        mutate_run_payload(user_email, run_id, complete)
        _emit_document_ready(user_email, "template", artifact)
    except Exception as exc:
        _mark_document_failure(user_email, run_id, f"template:{template}", str(exc))


def _prepare_tailored_document(user_email: str, run_id: int, artifact_id: str) -> None:
    try:
        run = run_for_user(user_email, run_id)
        if not run:
            return
        payload = run.get("payload") or {}
        resume, report, config, resume_hash = _document_inputs(payload)
        job_payload = next(item for item in payload.get("jobs", []) if item.get("tailored_resume_id") == artifact_id)
        job = _job_from_payload(job_payload)
        template = _run_template(payload, for_tailored=True)
        key = document_cache_key(resume_hash, config.profile, config.application.resume_page_target, job, template=template)
        artifact, _ = cached_document(
            config.application.data_dir,
            key,
            lambda output: write_tailored_resume(
                resume, report, config.profile, output, job,
                page_target=config.application.resume_page_target, template=template,
            ),
        )
        artifact = _publish_document_artifact(
            artifact, user_email, str(payload.get("generated_at") or run_id), f"tailored/{artifact_id}"
        )
        # What changed, with the resume line that supports every added skill.
        artifact["change_summary"] = change_summary(resume, job, artifact)

        def complete(current: dict) -> dict:
            improved = dict(current.get("improved_resume") or {})
            artifacts = [item for item in improved.get("tailored_resumes", []) if item.get("artifact_id") != artifact_id]
            artifacts.append(artifact)
            statuses = dict(improved.get("tailored_statuses") or {})
            statuses[artifact_id] = {"status": "ready", "validation": artifact.get("validation", {}), "change_summary": artifact.get("change_summary", {})}
            improved.update({"tailored_resumes": artifacts, "tailored_statuses": statuses})
            current["improved_resume"] = improved
            return current

        mutate_run_payload(user_email, run_id, complete)
        _emit_document_ready(user_email, "tailored", artifact)
    except Exception as exc:
        _mark_document_failure(user_email, run_id, artifact_id, str(exc))


def _emit_document_ready(user_email: str, kind: str, artifact: dict) -> None:
    validation = artifact.get("validation") or {}
    facts = validation.get("factual_consistency") or {}
    metrics.emit(
        "resume_ready", user_email=user_email, kind=kind, passed=bool(validation.get("passed")),
        page_count=validation.get("page_count"), page_target_met=bool(validation.get("page_target_met")),
        factual_passed=bool(facts.get("passed", True)),
    )


def _mark_document_failure(user_email: str, run_id: int, artifact_id: str, detail: str) -> None:
    kind = "base" if artifact_id == "base" else "template" if artifact_id.startswith("template:") else "tailored"
    metrics.emit("resume_failed", user_email=user_email, kind=kind, factual="validation failed" in detail.casefold())
    def fail(current: dict) -> dict:
        improved = dict(current.get("improved_resume") or {})
        message = re.sub(r"\s+", " ", detail).strip()[:300]
        if artifact_id == "base":
            improved.update({"status": "failed", "error": message})
        elif kind == "template":
            statuses = dict(improved.get("template_statuses") or {})
            statuses[artifact_id.removeprefix("template:")] = {"status": "failed", "error": message}
            improved["template_statuses"] = statuses
        else:
            statuses = dict(improved.get("tailored_statuses") or {})
            statuses[artifact_id] = {"status": "failed", "error": message}
            improved["tailored_statuses"] = statuses
        current["improved_resume"] = improved
        return current

    mutate_run_payload(user_email, run_id, fail)


def _publish_document_artifact(artifact: dict[str, object], user_email: str, generated_at: str, suffix: str) -> dict[str, object]:
    published = dict(artifact)
    prefix = f"artifacts/{normalize_email(user_email)}/{generated_at}/improved_resume/{suffix}"
    for file_format in ("docx", "pdf"):
        path = artifact.get(f"{file_format}_path")
        if path:
            published[f"{file_format}_uri"] = upload_file(str(path), prefix)
    return published


def _document_inputs(payload: dict) -> tuple[Resume, AtsReport, AppConfig, str]:
    improved = payload.get("improved_resume") or {}
    source = improved.get("_resume_snapshot") or {}
    resume = Resume(
        str(source.get("path", "")), str(source.get("text", "")),
        tuple(source.get("inferred_skills", ())), tuple(source.get("inferred_roles", ())),
        dict(source.get("sections", {})),
    )
    report_data = dict(payload.get("ats_report") or {})
    for field in ("strengths", "improvements", "missing_keywords", "detected_sections", "matched_keywords"):
        report_data[field] = tuple(report_data.get(field, ()))
    report_data["score_breakdown"] = tuple(tuple(item) for item in report_data.get("score_breakdown", ()))
    report_data["score_range"] = tuple(report_data.get("score_range", (0, 100)))
    config = _config_from_snapshot(payload.get("_config_snapshot") or {})
    return resume, AtsReport(**report_data), config, str(improved.get("_resume_hash") or "")


def _config_from_snapshot(source: dict) -> AppConfig:
    profile = dict(source.get("profile") or {})
    search = dict(source.get("search") or {})
    application = dict(source.get("application") or {})
    email = dict(source.get("email") or {})
    for field in ("target_roles", "locations", "skills"):
        profile[field] = tuple(profile.get(field, ()))
    search["portals"] = tuple(search.get("portals", DEFAULT_PORTALS))
    return AppConfig(CandidateProfile(**profile), SearchConfig(**search), ApplicationConfig(**application), EmailConfig(**email))


def _job_from_payload(source: dict) -> JobLead:
    values = dict(source)
    values["match_reasons"] = tuple(values.get("match_reasons", ()))
    values["additional_skills"] = tuple(values.get("additional_skills", ()))
    return JobLead(**values)


def _publish_improved_resume(improved_resume: dict[str, object], user_email: str, generated_at: str) -> dict[str, object]:
    published = dict(improved_resume)
    prefix = f"artifacts/{normalize_email(user_email)}/{generated_at}/improved_resume"
    for file_format in ("docx", "pdf"):
        file_path = improved_resume.get(f"{file_format}_path")
        if file_path:
            published[f"{file_format}_uri"] = upload_file(str(file_path), prefix)
    tailored: list[dict[str, object]] = []
    for artifact in improved_resume.get("tailored_resumes", []):
        if not isinstance(artifact, dict):
            continue
        item = dict(artifact)
        artifact_prefix = f"{prefix}/tailored/{item.get('artifact_id', 'resume')}"
        for file_format in ("docx", "pdf"):
            file_path = item.get(f"{file_format}_path")
            if file_path:
                item[f"{file_format}_uri"] = upload_file(str(file_path), artifact_prefix)
        tailored.append(item)
    published["tailored_resumes"] = tailored
    return published


def _application_payload(result) -> dict:
    payload = asdict(result)
    draft_path = _draft_path_from_detail(result.status, result.detail)
    if draft_path:
        payload["draft_path"] = str(draft_path)
        payload["draft_message"] = _read_draft_message(draft_path)
    return payload


def _draft_path_from_detail(status: str, detail: str) -> Path | None:
    if status == "drafted":
        return Path(detail)
    if "Draft saved to " in detail:
        return Path(detail.rsplit("Draft saved to ", 1)[1])
    return None


def _read_draft_message(path: Path) -> str:
    try:
        if path.exists() and path.is_file():
            return path.read_text(encoding="utf-8")
    except OSError:
        return ""
    return ""


def _application_summary(results) -> dict[str, int]:
    summary = {"drafted": 0, "pending_approval": 0, "emailed": 0, "email_failed": 0, "skipped": 0}
    for result in results:
        summary[result.status] = summary.get(result.status, 0) + 1
    return summary


def _history_item(trigger: str, started_at: str, result: dict) -> dict:
    return {
        "trigger": trigger,
        "started_at": started_at,
        "finished_at": result["generated_at"],
        "status": "completed",
        "ats_score": result["ats_report"]["score"],
        "jobs": len(result["jobs"]),
        "applications": result["application_summary"],
    }


async def save_resume_upload(resume: UploadFile, user_email: str = "anonymous") -> StoredObject:
    suffix = Path(resume.filename or "").suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail="Upload a PDF, DOCX, TXT, or MD resume.")
    upload_dir = _user_upload_dir(user_email)
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / f"{datetime.now().strftime('%Y%m%d%H%M%S')}-{Path(resume.filename or 'resume').name}"
    with target.open("wb") as handle:
        shutil.copyfileobj(resume.file, handle)
    uri = upload_file(target, f"uploads/{normalize_email(user_email)}/{target.stem}")
    return StoredObject(local_path=target, uri=uri)


async def resolve_resume(resume: UploadFile | None, user_email: str) -> StoredObject:
    if resume and resume.filename:
        return await save_resume_upload(resume, user_email)
    saved_profile = user_profile(user_email)
    # After New search the form is empty on purpose: do not reuse the daily schedule's resume.
    saved_schedule = schedule_for_user(user_email) if saved_profile is None else None
    resume_path = (saved_profile or {}).get("resume_path") or (saved_schedule or {}).get("resume_path") or ""
    resume_uri = (saved_profile or {}).get("resume_uri") or (saved_schedule or {}).get("resume_uri") or ""
    path = Path(resume_path) if resume_path else Path()
    if resume_path and path.exists():
        return StoredObject(local_path=path, uri=resume_uri)
    if resume_uri:
        return StoredObject(local_path=download_file(resume_uri, _user_upload_dir(user_email)), uri=resume_uri)
    raise HTTPException(status_code=400, detail="Upload a resume before running or scheduling the agent.")


def _config_for_user(user_email: str, config: AppConfig) -> AppConfig:
    return replace(
        config,
        application=replace(config.application, data_dir=str(_user_data_dir(user_email))),
    )


def _user_data_dir(user_email: str) -> Path:
    user_key = hashlib.sha256(normalize_email(user_email).encode("utf-8")).hexdigest()[:20]
    return DATA_DIR / "users" / user_key


def _user_upload_dir(user_email: str) -> Path:
    return _user_data_dir(user_email) / "uploads"


def _save_profile(user_email: str, config: AppConfig, resume: StoredObject) -> None:
    save_user_profile(
        user_email,
        _config_payload(config),
        resume_path=str(resume.local_path),
        resume_uri=resume.uri,
        resume_name=resume.local_path.name,
    )


def _profile_for_user(user_email: str) -> dict:
    saved = user_profile(user_email)
    scheduled = schedule_for_user(user_email)
    if saved and not (saved.get("profile_payload") or {}):
        # After New search or sign-out: an empty form, even when a daily run is scheduled.
        blank = _blank_profile(user_email)
        blank["daily_at"] = (scheduled or {}).get("daily_at") or ""
        return blank
    if saved:
        payload = saved.get("profile_payload") or {}
        view = _profile_view(payload, saved)
        view["daily_at"] = (scheduled or {}).get("daily_at") or ""
        return view
    if scheduled:
        view = _profile_view(
            scheduled.get("config_payload") or {},
            {
                "resume_path": scheduled.get("resume_path") or "",
                "resume_uri": scheduled.get("resume_uri") or "",
                "resume_name": Path(scheduled.get("resume_path") or "").name,
            },
        )
        view["daily_at"] = scheduled.get("daily_at") or ""
        return view
    # A brand-new account: offer the sign-in email, since the first resume is usually the user's own.
    return {**_blank_profile(user_email), "is_blank": False, "email": normalize_email(user_email)}


def _blank_profile(user_email: str) -> dict:
    return {
        "is_blank": True,
        "name": "",
        "email": "",  # after New search or sign-out the form may be for someone else
        "phone": "",
        "linkedin_profile_url": "",
        "naukri_profile_url": "",
        "target_roles": "",
        "locations": "",
        "skills": "",
        "experience_years": 0,
        "job_description": "",
        "job_area": "",
        "max_jobs_per_portal": 15,
        "application_mode": "draft",
        "daily_at": "",
        "resume_name": "",
        "resume_uri": "",
    }


def _profile_view(payload: dict, stored: dict) -> dict:
    profile = payload.get("profile") or {}
    search = payload.get("search") or {}
    application = payload.get("application") or {}
    return {
        "name": profile.get("name", ""),
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "linkedin_profile_url": profile.get("linkedin_profile_url", ""),
        "naukri_profile_url": profile.get("naukri_profile_url", ""),
        "target_roles": ", ".join(profile.get("target_roles") or ()),
        "locations": ", ".join(profile.get("locations") or ()),
        "skills": ", ".join(profile.get("skills") or ()),
        "experience_years": max(0.0, float(profile.get("experience_years", 0) or 0)),
        "job_description": str(profile.get("job_description", "") or ""),
        "job_area": str(profile.get("job_area", "") or ""),
        "max_jobs_per_portal": int(search.get("max_jobs_per_portal", 15)),
        "application_mode": application.get("mode", "draft"),
        "resume_name": stored.get("resume_name") or Path(stored.get("resume_path") or "").name,
        "resume_uri": stored.get("resume_uri") or "",
    }


def _persisted_scheduler_snapshot(user_email: str) -> dict:
    saved = schedule_for_user(user_email)
    if not saved:
        return _empty_scheduler_snapshot()
    return {
        "running": bool(saved.get("active")),
        "daily_at": saved.get("daily_at"),
        "timezone": (saved.get("timezone") if saved.get("active") else SCHEDULE_TIMEZONE) or SCHEDULE_TIMEZONE,
        "next_run_at": saved.get("next_run_at"),
        "created_at": saved.get("created_at"),
        "last_run_at": saved.get("last_run_at"),
        "last_error": saved.get("last_error"),
        "resume_path": saved.get("resume_path"),
        "last_result": saved.get("last_result"),
        "history": [],
    }


def _run_history_item(run: dict) -> dict:
    payload = run.get("payload") or {}
    return {
        "trigger": run.get("trigger") or payload.get("trigger") or "manual",
        "finished_at": run.get("generated_at") or payload.get("generated_at") or "",
        "status": "completed",
        "ats_score": run.get("ats_score", 0),
        "jobs": run.get("job_count", 0),
        "applications": run.get("application_summary") or {},
    }


def _run_with_payload_id(run: dict) -> dict:
    payload = dict(run.get("payload") or {})
    run_id = int(run.get("id") or payload.get("run_id") or 0)
    payload["run_id"] = run_id
    return {**run, "payload": _client_run_payload(payload, run_id)}


def _client_run_payload(payload: dict, run_id: int) -> dict:
    client_payload = dict(payload)
    client_payload.pop("_config_snapshot", None)
    client_payload.pop("_search_profile", None)
    page = paginate_jobs(
        list(payload.get("jobs") or []),
        run_id=run_id,
        secret=APP_SECRET,
        limit=DEFAULT_JOB_PAGE_SIZE,
    )
    client_payload["run_id"] = run_id
    client_payload["jobs"] = page["jobs"]
    client_payload["job_page"] = page["page"]
    client_payload["job_count"] = page["page"]["total"]
    applications = list(payload.get("applications") or [])
    client_payload["applications"] = applications[:1]
    client_payload["application_count"] = len(applications)
    improved = dict(client_payload.get("improved_resume") or {})
    improved.pop("tailored_resumes", None)
    improved.pop("template_resumes", None)
    improved["template_statuses"] = _template_statuses(dict(client_payload.get("improved_resume") or {}))
    improved.pop("_resume_snapshot", None)
    improved.pop("_resume_hash", None)
    client_payload["improved_resume"] = improved
    return client_payload


def _mock_test_candidate_jobs(user_email: str, run_limit: int = 3) -> list[tuple[int, dict]]:
    """The user's job descriptions first, then jobs from recent runs, newest first and de-duplicated."""
    from . import prep_db
    from .job_prep import as_job

    seen: set[str] = set()
    jobs: list[tuple[int, dict]] = []
    for record in prep_db.job_descriptions(user_email, limit=10):
        job = as_job(record)
        seen.add(_mock_test_job_id(job))
        jobs.append((0, job))
    for run in latest_runs(user_email, limit=run_limit):
        run_id = int(run.get("payload_run_id") or run.get("id") or 0)
        for job in (run.get("payload") or {}).get("jobs") or []:
            if not isinstance(job, dict) or not job.get("title"):
                continue
            stable_id = _mock_test_job_id(job)
            if stable_id in seen:
                continue
            seen.add(stable_id)
            jobs.append((run_id, job))
            if len(jobs) >= 60:
                return jobs
    return jobs


def _mock_test_job_id(job: dict) -> str:
    return f"{job.get('portal') or ''}:{job.get('source_id') or job.get('url') or ''}".lower()


def _mock_test_job(user_email: str, job_id: str, run_id: int | None) -> dict | None:
    if not job_id:
        return None
    from .job_prep import as_job, record_id_from_job_id

    description_id = record_id_from_job_id(job_id)
    if description_id is not None:
        from . import prep_db

        record = prep_db.job_description(user_email, description_id)
        return as_job(record) if record else None
    if run_id:
        run = run_for_user(user_email, int(run_id))
        for job in ((run or {}).get("payload") or {}).get("jobs") or []:
            if isinstance(job, dict) and _mock_test_job_id(job) == job_id:
                return job
    return next((job for _, job in _mock_test_candidate_jobs(user_email) if _mock_test_job_id(job) == job_id), None)


def _mock_test_job_summary(job: dict, run_id: int) -> dict:
    metadata = job.get("source_metadata") or {}
    return {
        "job_id": _mock_test_job_id(job),
        "run_id": run_id,
        # Practice for a pasted or uploaded JD is labelled so students can find it.
        "title": f"{job.get('title') or 'Role'} (job description)" if job.get("portal") == "jd" else job.get("title") or "",
        "company": job.get("company") or "",
        "location": job.get("location") or "",
        "portal": job.get("portal") or "",
        "match_score": job.get("match_score") or 0,
        "skills": list(dict.fromkeys([
            *list(metadata.get("matched_skills") or ()),
            *list(job.get("additional_skills") or ()),
            *list(metadata.get("missing_required_skills") or ()),
        ]))[:10],
    }


def _mock_test_client_payload(record: dict) -> dict:
    """Shape a stored test for the browser; the key is included only after grading."""
    completed = record.get("status") == "completed"
    monitoring = proctor.state(str(record.get("user_email") or ""), "mock_test", int(record.get("id") or 0))
    terminated = bool(monitoring and monitoring["status"] == "terminated")
    payload = {
        "test_id": record.get("id"),
        "status": "terminated" if terminated else record.get("status"),
        "job_id": record.get("job_id") or "",
        "run_id": record.get("run_id"),
        "job_title": record.get("job_title") or "General practice",
        "company": record.get("company") or "",
        "length": record.get("length"),
        "difficulty": record.get("difficulty"),
        "topics": record.get("topics") or [],
        "time_limit_seconds": int(record.get("time_limit_seconds") or 0),
        "started_at": record.get("started_at"),
        "completed_at": record.get("completed_at"),
        "questions": [] if terminated else public_questions(record.get("questions") or []),
        "monitoring": monitoring,
        "difficulty_mix": {
            name: sum(1 for item in record.get("questions") or [] if item.get("difficulty") == name) for name in ("easy", "medium", "hard")
        },
        "coding_count": sum(1 for item in record.get("questions") or [] if item.get("kind") == "code"),
    }
    if completed:
        payload["scorecard"] = record.get("scorecard") or {}
    else:
        started = _parse_iso_time(record.get("started_at"))
        elapsed = (datetime.now(timezone.utc) - started).total_seconds() if started else 0
        payload["remaining_seconds"] = max(0, int(payload["time_limit_seconds"] - elapsed))
    return payload


def _mock_test_history_item(record: dict) -> dict:
    scorecard = record.get("scorecard") or {}
    return {
        "test_id": record.get("id"),
        "job_title": record.get("job_title") or "General practice",
        "company": record.get("company") or "",
        "length": record.get("length"),
        "difficulty": record.get("difficulty"),
        "score": record.get("score"),
        "total": record.get("total"),
        "percent": record.get("percent"),
        "grade": scorecard.get("grade", ""),
        "readiness": (scorecard.get("readiness") or {}).get("label", ""),
        "completed_at": record.get("completed_at"),
    }


def _request_context(request: Request) -> RequestContext:
    """End-user IP/User-Agent; behind CloudFront/ALB the first forwarded hop."""
    forwarded = request.headers.get("x-forwarded-for", "")
    user_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "")
    return RequestContext(user_ip=user_ip[:64], user_agent=request.headers.get("user-agent", "")[:300])


def _parse_iso_time(value: object) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _mock_interview_payload(profile: dict, latest_payload: dict | None = None) -> dict:
    latest_payload = latest_payload or {}
    roles = _split_csv(profile.get("target_roles", ""))
    skills = _split_csv(profile.get("skills", ""))
    if latest_payload.get("ats_report"):
        skills = _ordered_unique((*skills, *tuple(latest_payload.get("ats_report", {}).get("missing_keywords") or ())))
    roles = roles or tuple(latest_payload.get("ats_report", {}).get("target_roles") or ()) or ("Data Engineer",)
    skills = skills or ("Python", "SQL", "Spark", "AWS")
    level = interview_level(float(profile.get("experience_years") or 0), roles[0] if roles else "")
    area = str(profile.get("job_area") or "")
    questions = _mock_interview_questions_for(roles, skills, level, area)
    return {
        "job_area": area,
        "roles": roles,
        "skills": skills,
        "level": level,
        "experience_years": float(profile.get("experience_years") or 0),
        "question_count": sum(len(group["questions"]) for group in questions),
        "groups": questions,
        "coding_slots": CODING_SLOTS if is_technical_interview(roles, skills) else {mode: 0 for mode in CODING_SLOTS},
    }


def _job_interview_payload(job: dict, base: dict) -> dict:
    """Point the interview at one job lead: its title, skills and posting."""
    focus = job_interview_focus(job)
    roles = (focus["title"],)
    skills = tuple(_ordered_unique((*focus["skills"], *focus["gaps"]))) or tuple(base.get("skills") or ())
    required = job.get("required_experience")
    years = float(required) if isinstance(required, (int, float)) else float(base.get("experience_years") or 0)
    level = interview_level(years, focus["title"])
    groups = _mock_interview_questions_for(roles, skills, level, str(base.get("job_area") or ""))
    job_fit_group = build_job_fit_group(focus)
    ai_questions = _cached_ai_interview_questions(focus, level)
    if ai_questions:
        known = {question.casefold() for question in job_fit_group["questions"]}
        extra = [question for question in ai_questions if question.casefold() not in known]
        job_fit_group = {**job_fit_group, "questions": [*job_fit_group["questions"][:1], *extra, *job_fit_group["questions"][1:]]}
    return {
        "roles": roles,
        "skills": skills,
        "level": level,
        "experience_years": years,
        "coding_slots": CODING_SLOTS if is_technical_interview(roles, skills) else {mode: 0 for mode in CODING_SLOTS},
        "question_count": sum(len(group["questions"]) for group in groups) + len(job_fit_group["questions"]),
        "groups": groups,
        "job_fit_group": job_fit_group,
        "job": {
            "job_id": _mock_test_job_id(job),
            "title": focus["title"],
            "company": focus["company"],
            "location": focus["location"],
            "skills": list(focus["skills"]),
            "gaps": list(focus["gaps"]),
            "responsibilities": list(focus["responsibilities"]),
            "has_description": focus["has_description"],
        },
    }


_AI_QUESTION_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ai-questions")
_ai_question_jobs: set[str] = set()


def _cached_ai_interview_questions(focus: dict, level: str) -> list[str]:
    """AI questions for this posting if already written; otherwise start writing them for next time.
    The interview page never waits for the AI."""
    from . import ai_store
    from .ai_practice import QUESTIONS_TTL, job_interview_questions

    if not llm_client.enabled_for("practice"):
        return []
    description = " ".join(focus.get("responsibilities") or []) + " " + " ".join(focus.get("skills") or [])
    key = "interview:" + ai_store.digest(focus.get("title"), focus.get("company"), description[:3000], level)
    stored = ai_store.cached(key, QUESTIONS_TTL)
    if stored is not None:
        return list(stored.get("questions") or [])
    if key not in _ai_question_jobs and len(_ai_question_jobs) < 50:
        _ai_question_jobs.add(key)
        future = _AI_QUESTION_EXECUTOR.submit(contextvars.copy_context().run, job_interview_questions, dict(focus), level)
        future.add_done_callback(lambda _: _ai_question_jobs.discard(key))
    return []


def _mock_interview_questions_for(roles: tuple[str, ...], skills: tuple[str, ...], level: str = "mid", area: str = "") -> list[dict]:
    return build_question_groups(roles, skills, level, area)


def _interview_mode_for_limit(limit: int) -> str:
    if limit <= 5:
        return "quick"
    if limit >= 10:
        return "deep"
    return "standard"


def _interview_question_sequence(
    groups: list[dict],
    limit: int,
    mode: str = "standard",
    *,
    previous_questions: tuple[dict | str, ...] | list[dict | str] = (),
    seed: str | None = None,
) -> list[dict]:
    return select_question_sequence(
        groups,
        limit,
        mode,
        previous_questions=previous_questions,
        seed=seed,
    )


def _accent_for_region(region: str) -> dict:
    normalized = region.strip().lower()
    accents = {
        "india": {"label": "Indian English", "lang": "en-IN", "azure_voice": "en-IN-NeerjaNeural", "female_voice_hints": ["Heera", "Veena", "Aditi", "Raveena", "Neerja", "Kavya", "Swara"], "male_voice_hints": ["Ravi", "Prabhat", "Kunal"]},
        "united states": {"label": "US English", "lang": "en-US", "azure_voice": "en-US-JennyNeural", "female_voice_hints": ["Zira", "Jenny", "Aria", "Samantha", "Ava", "Joanna", "Salli"], "male_voice_hints": ["David", "Mark", "Guy", "Christopher", "Eric"]},
        "usa": {"label": "US English", "lang": "en-US", "azure_voice": "en-US-JennyNeural", "female_voice_hints": ["Zira", "Jenny", "Aria", "Samantha", "Ava", "Joanna", "Salli"], "male_voice_hints": ["David", "Mark", "Guy", "Christopher", "Eric"]},
        "united kingdom": {"label": "British English", "lang": "en-GB", "azure_voice": "en-GB-SoniaNeural", "female_voice_hints": ["Hazel", "Sonia", "Libby", "Susan", "Amy", "Emma"], "male_voice_hints": ["George", "Ryan", "Arthur", "Brian"]},
        "uk": {"label": "British English", "lang": "en-GB", "azure_voice": "en-GB-SoniaNeural", "female_voice_hints": ["Hazel", "Sonia", "Libby", "Susan", "Amy", "Emma"], "male_voice_hints": ["George", "Ryan", "Arthur", "Brian"]},
        "australia": {"label": "Australian English", "lang": "en-AU", "azure_voice": "en-AU-NatashaNeural", "female_voice_hints": ["Karen", "Catherine", "Olivia", "Nicole", "Natasha"], "male_voice_hints": ["Lee", "William", "Darren"]},
        "canada": {"label": "Canadian English", "lang": "en-CA", "azure_voice": "en-CA-ClaraNeural", "female_voice_hints": ["Clara", "Linda"], "male_voice_hints": ["Liam"]},
        "singapore": {"label": "Singapore English", "lang": "en-SG", "azure_voice": "en-SG-LunaNeural", "female_voice_hints": ["Luna", "Seraphina", "Jia"], "male_voice_hints": ["Wayne"]},
    }
    if normalized not in accents:
        raise HTTPException(status_code=400, detail="Choose India, United States, United Kingdom, Australia, Canada, or Singapore.")
    return {**accents[normalized], "interviewer": "Sarah", "gender": "Female"}


@app.get("/api/mock-interview/accents")
def interviewer_accents(job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    require_user(job_agent_session)
    countries = ("India", "United States", "United Kingdom", "Australia", "Canada", "Singapore")
    return {
        "accents": [{"region": country, **_accent_for_region(country)} for country in countries],
        "tts_provider": "azure" if AZURE_SPEECH_KEY and AZURE_SPEECH_REGION else "browser",
        "preview_text": "Hello, I'm Sarah, your interviewer. Tell me about a project you are proud of and the impact of your work.",
    }


@app.post("/api/mock-interview/speech/preview")
def preview_interviewer_accent(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> Response:
    user_email = require_user(job_agent_session)
    voice = _accent_for_region(str(payload.get("region") or "India"))
    if not AZURE_SPEECH_KEY or not AZURE_SPEECH_REGION:
        raise HTTPException(status_code=503, detail="This interviewer voice isn't available right now. Questions are still shown as text.")
    enforce_limit("speech", user_email)  # previews call Azure too; same hourly budget
    try:
        audio = _azure_speech_audio(
            "Hello, I'm Sarah, your interviewer. Tell me about a project you are proud of and the impact of your work.", voice
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="This regional voice is temporarily unavailable. Please retry.") from exc
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/mock-interview/speech")
def mock_interview_speech(
    payload: Annotated[dict, Body()],
    job_agent_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> Response:
    user_email = require_user(job_agent_session)
    enforce_limit("speech", user_email)
    if not AZURE_SPEECH_KEY or not AZURE_SPEECH_REGION:
        raise HTTPException(status_code=503, detail="This interviewer voice isn't available right now. Questions are still shown as text.")
    session_id = int(payload.get("session_id") or 0)
    question_id = str(payload.get("question_id") or "")
    session = mock_interview_session(user_email, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    question = next((item for item in session.get("questions") or [] if str(item.get("id") or "") == question_id), None)
    if not question:
        raise HTTPException(status_code=404, detail="Interview question not found.")
    voice = _accent_for_region(str(session.get("region") or "India"))
    try:
        audio = _azure_speech_audio(str(question.get("question") or ""), voice)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Neural interviewer voice is temporarily unavailable.") from exc
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=300"})


def _azure_speech_audio(text: str, voice: dict) -> bytes:
    endpoint = f"https://{AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
    language = str(voice.get("lang") or "en-US")
    voice_name = str(voice.get("azure_voice") or "en-US-JennyNeural")
    ssml = (
        f"<speak version='1.0' xml:lang='{language}'>"
        f"<voice xml:lang='{language}' xml:gender='Female' name='{voice_name}'>"
        f"{xml_escape(text[:1200])}</voice></speak>"
    )
    response = requests.post(
        endpoint,
        headers={
            "Ocp-Apim-Subscription-Key": AZURE_SPEECH_KEY,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "job-hunting-agent",
        },
        data=ssml.encode("utf-8"),
        timeout=20,
    )
    response.raise_for_status()
    return response.content


def _score_mock_interview(
    answers: list[dict],
    questions: list[dict],
    *,
    roles: tuple[str, ...] = (),
    skills: tuple[str, ...] = (),
    interview_mode: str = "",
) -> dict:
    return evaluate_interview(
        answers,
        questions,
        roles=roles,
        skills=skills,
        interview_mode=interview_mode,
    )


def _ordered_unique(values: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = value.strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return tuple(result)


def build_config_from_form(
    *,
    name: str,
    email: str,
    phone: str,
    linkedin_profile_url: str,
    naukri_profile_url: str,
    target_roles: str,
    locations: str,
    skills: str,
    application_mode: str,
    max_jobs_per_portal: int,
    experience_years: float = 0,
    job_description: str = "",
    job_area: str = "",
) -> AppConfig:
    from .job_areas import clean_area

    if application_mode not in {"draft", "email"}:
        raise HTTPException(status_code=400, detail="application_mode must be draft or email.")
    return AppConfig(
        profile=CandidateProfile(
            name=name.strip(),
            email=email.strip(),
            phone=phone.strip(),
            linkedin_profile_url=_profile_link(linkedin_profile_url, "linkedin.com", "LinkedIn"),
            naukri_profile_url=_profile_link(naukri_profile_url, "naukri.com", "Naukri"),
            target_roles=_split_csv(target_roles),
            locations=_split_csv(locations),
            skills=_split_csv(skills),
            experience_years=max(0.0, min(float(experience_years or 0), 50.0)),
            job_description=job_description.strip(),
            job_area=clean_area(job_area),
        ),
        search=SearchConfig(max_jobs_per_portal=max(1, min(max_jobs_per_portal, 50))),
        application=ApplicationConfig(mode=application_mode, data_dir=str(DATA_DIR)),
        email=EmailConfig(
            smtp_host=os.getenv("JOB_AGENT_SMTP_HOST", ""),
            smtp_port=int(os.getenv("JOB_AGENT_SMTP_PORT", "587")),
            username=os.getenv("JOB_AGENT_SMTP_USERNAME", ""),
            password=os.getenv("JOB_AGENT_SMTP_PASSWORD", ""),
            from_email=os.getenv("JOB_AGENT_SMTP_FROM", email.strip()),
        ),
    )


def _job_area_other(area: str) -> str:
    from .job_areas import AREA_NAMES

    return area if area and area not in AREA_NAMES else ""


def _job_area_options(area: str) -> str:
    """<option>s for the Job area select; an area typed under Other selects Other."""
    from .job_areas import AREA_NAMES, OTHER_AREA

    chosen = OTHER_AREA if _job_area_other(area) else area
    options = ['<option value="">Choose a job area</option>']
    for name in AREA_NAMES:
        selected = " selected" if name == chosen else ""
        options.append(f'<option value="{_escape_html(name)}"{selected}>{_escape_html(name)}</option>')
    return "".join(options)


def _profile_link(value: str, domain: str, label: str) -> str:
    """Normalise an optional profile link; reject anything off the portal's domain.

    These links are written into recruiter emails, so a typo or an unrelated
    URL would go out with every application.
    """
    cleaned = value.strip()
    if not cleaned:
        return ""
    if not re.match(r"^https?://", cleaned, re.I):
        cleaned = "https://" + cleaned.lstrip("/")
    try:
        parts = urlsplit(cleaned)
    except ValueError:
        parts = None
    host = (parts.hostname or "").casefold() if parts else ""
    if not parts or parts.scheme.casefold() not in {"http", "https"} or not (host == domain or host.endswith("." + domain)):
        raise HTTPException(status_code=400, detail=f"{label} profile URL must be a {domain} link, for example https://www.{domain}/...")
    return cleaned


def _split_csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _parse_hhmm(value: str) -> tuple[int, int]:
    try:
        hour_text, minute_text = value.split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Daily time must be in HH:MM format.") from exc
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise HTTPException(status_code=400, detail="Daily time must be a valid 24-hour time.")
    return hour, minute


def _next_run_time(hour: int, minute: int, zone: ZoneInfo | None = None) -> datetime:
    zone = zone or _timezone(SCHEDULE_TIMEZONE)
    now = datetime.now(zone)
    next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if next_run <= now:
        next_run += timedelta(days=1)
    return next_run


def _timezone(timezone_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name or SCHEDULE_TIMEZONE)
    except ZoneInfoNotFoundError:
        return ZoneInfo(SCHEDULE_TIMEZONE)


def _config_payload(config: AppConfig) -> dict:
    return {
        "profile": asdict(config.profile),
        "search": asdict(config.search),
        "application": asdict(config.application),
        "email": {
            "smtp_host": config.email.smtp_host,
            "smtp_port": config.email.smtp_port,
            "username": config.email.username,
            "from_email": config.email.from_email,
        },
    }


def _config_from_payload(payload: dict) -> AppConfig:
    profile = payload.get("profile", {})
    search = payload.get("search", {})
    application = payload.get("application", {})
    return AppConfig(
        profile=CandidateProfile(
            name=profile.get("name", ""),
            email=profile.get("email", ""),
            phone=profile.get("phone", ""),
            linkedin_profile_url=profile.get("linkedin_profile_url", ""),
            naukri_profile_url=profile.get("naukri_profile_url", ""),
            target_roles=tuple(profile.get("target_roles", ())),
            locations=tuple(profile.get("locations", ())),
            skills=tuple(profile.get("skills", ())),
            experience_years=max(0.0, float(profile.get("experience_years", 0) or 0)),
            job_description=str(profile.get("job_description", "") or ""),
            job_area=str(profile.get("job_area", "") or ""),
        ),
        search=SearchConfig(
            max_jobs_per_portal=int(search.get("max_jobs_per_portal", 15)),
            freshness_days=int(search.get("freshness_days", 14)),
            include_remote=bool(search.get("include_remote", True)),
            validate_job_links=bool(search.get("validate_job_links", True)),
            # Saved schedules keep their portals, plus any source added since they were saved.
            portals=tuple(dict.fromkeys((*tuple(search.get("portals") or ()), *DEFAULT_PORTALS))),
        ),
        application=ApplicationConfig(
            mode=application.get("mode", "draft"),
            cover_letter_tone=application.get("cover_letter_tone", "concise"),
            data_dir=application.get("data_dir", str(DATA_DIR)),
            resume_page_target=max(1, min(int(application.get("resume_page_target", 2)), 3)),
            tailor_each_job=bool(application.get("tailor_each_job", True)),
        ),
        email=EmailConfig(
            smtp_host=os.getenv("JOB_AGENT_SMTP_HOST", ""),
            smtp_port=int(os.getenv("JOB_AGENT_SMTP_PORT", "587")),
            username=os.getenv("JOB_AGENT_SMTP_USERNAME", ""),
            password=os.getenv("JOB_AGENT_SMTP_PASSWORD", ""),
            from_email=os.getenv("JOB_AGENT_SMTP_FROM", profile.get("email", "")),
        ),
    )


def _escape_html(value: str) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#039;")
    )


_AUTH_BRAND = r"""
    <section class="auth-brand">
      <a class="brand" href="/login" aria-label="Job Hunting Agent"><span class="brand-mark">__BRAND_MARK__</span>__BRAND_NAME__</a>
      <div>
        <h1>__HEADLINE__</h1>
        <p>__LEDE__</p>
      </div>
      <ul class="auth-points">__POINTS__</ul>
    </section>
"""
_STUDENT_POINTS = """
        <li><span class="mark" aria-hidden="true">1</span><span><b>Resume score</b>The ATS score, and the fixes that raise it.</span></li>
        <li><span class="mark" aria-hidden="true">2</span><span><b>Matched jobs</b>Openings from LinkedIn, Naukri and other boards that fit your skills and experience.</span></li>
        <li><span class="mark" aria-hidden="true">3</span><span><b>Interview practice</b>Mock tests and interviews for the roles you apply to.</span></li>"""
_PLACEMENT_POINTS = """
        <li><span class="mark" aria-hidden="true">1</span><span><b>Invite students</b>Add your students by email, batch and course.</span></li>
        <li><span class="mark" aria-hidden="true">2</span><span><b>Compare by batch</b>Resume scores, practice and readiness for each batch.</span></li>
        <li><span class="mark" aria-hidden="true">3</span><span><b>Share a job description</b>Send an opening to a batch and see who is ready for it.</span></li>"""


_ADMIN_POINTS = """
        <li><span class="mark" aria-hidden="true">1</span><span><b>Access requests</b>Approve or reject people waiting to sign in.</span></li>
        <li><span class="mark" aria-hidden="true">2</span><span><b>Who can sign in</b>Kairoz only, or open to everyone, with one button.</span></li>
        <li><span class="mark" aria-hidden="true">3</span><span><b>People</b>The details everyone filled in, with an Excel download.</span></li>"""


def _auth_switch(current: str) -> str:
    """The two sign-ins side by side, with the current one marked, so people always know which one they are on."""
    def link(href: str, key: str, label: str) -> str:
        mark = ' aria-current="page"' if key == current else ""
        return f'<a href="{href}"{mark}>{label}</a>'

    return ('<nav class="auth-switch" aria-label="Choose how to sign in">'
            + link("/login", "person", "Student or teacher") + link("/institution/login", "placement", "Placement team")
            + link("/admin/login", "admin", "Admin") + "</nav>")


_EMAIL_CHECK_JS = r"""
    function validEmail(value) {
      const email = value.trim().toLowerCase();
      const basicEmail = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
      return email.length <= 254
        && basicEmail.test(email)
        && !email.includes('..')
        && !email.split('@')[0].startsWith('.')
        && !email.split('@')[0].endsWith('.');
    }
    function validateEmailField(input) {
      const email = input.value.trim().toLowerCase();
      input.value = email;
      input.setCustomValidity(validEmail(email) ? '' : 'Enter a valid email address like name@example.com.');
      return input.reportValidity();
    }
    function setStatus(text, kind) {
      status.textContent = text;
      status.className = `auth-status ${kind || ''}`;
    }
"""


def _auth_page(title: str, headline: str, lede: str, card: str, script: str, *, kind: str = "person") -> str:
    from .pages import ASSET_VERSION, head

    from .pages import BRAND_MARK, BRAND_NAME

    brand = (_AUTH_BRAND.replace("__HEADLINE__", headline).replace("__LEDE__", lede)
             .replace("__POINTS__", {"placement": _PLACEMENT_POINTS, "admin": _ADMIN_POINTS}.get(kind, _STUDENT_POINTS))
             .replace("__BRAND_MARK__", BRAND_MARK).replace("__BRAND_NAME__", BRAND_NAME))
    from .pages import language_picker

    return (
        head(title) + "</head><body class=\"ux\">"
        f'<main class="auth{ {"placement": " is-placement", "admin": " is-admin"}.get(kind, "") }">{brand}<section class="auth-side"><div class="auth-lang">{language_picker()}</div><div class="auth-card">{card}</div></section></main>'
        f'<script src="/static/ui/shell.js?v={ASSET_VERSION}"></script><script>{script}</script></body></html>'
    )


def _login_page(kind: str = "person") -> str:
    placement, admin = kind == "placement", kind == "admin"
    if admin:
        intro = r"""
        <span class="auth-kind">Admin</span>
        <h2>Admin sign in</h2>
        <p class="muted">For Kairoz admins only. We'll email you a 6-digit code.</p>"""
        links = r"""
        <a class="faint" href="/privacy">Privacy notice</a>"""
    elif placement:
        intro = r"""
        <span class="auth-kind">Placement team</span>
        <h2>Placement team sign in</h2>
        <p class="muted">Use your official college email. We'll email you a 6-digit code.</p>"""
        links = r"""
        <a href="/institutions/request">New placement team? Request an account</a>
        <a class="faint" href="/privacy">Privacy notice</a>"""
    else:
        intro = r"""
        <h2>Sign in</h2>
        <p class="muted">We'll email you a 6-digit code.</p>"""
        links = r"""
        <a href="/register">New here? Create an account</a>
        <a class="faint" href="/request-access">No access yet? Request access</a>
        <a class="faint" href="/privacy">Privacy notice</a>"""
    card = _auth_switch(kind) + r"""
        <div class="btn-row" style="gap:18px"><span class="step on" id="step-1"><b>1</b>Email</span><span class="step" id="step-2"><b>2</b>Code</span></div>""" + intro + r"""
        <form id="request-form" novalidate>
          <label class="field" for="email"><span class="field-label">Email <span class="req" aria-hidden="true">*</span></span><input id="email" name="email" type="email" autocomplete="email" maxlength="254" pattern="^[^\s@]+@[^\s@]+\.[^\s@]{2,}$" required autofocus></label>
          """ + ('<input name="kind" type="hidden" value="admin">' if admin else "") + r"""
          <button class="btn btn-primary" id="send-otp" type="submit">Send code</button>
        </form>
        <form id="verify-form" class="hidden" method="post" action="/api/auth/verify">
          <input id="verify-email" name="email" type="hidden">""" + ({"placement": '<input name="next" type="hidden" value="/institution">',
                                                                        "admin": '<input name="next" type="hidden" value="/admin/access">'}.get(kind, "")) + r"""
          <label class="field" for="otp">6-digit code<input id="otp" class="otp-input" name="otp" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="••••••" required></label>
          <button class="btn btn-primary" type="submit">Sign in</button>
          <button class="btn btn-quiet" id="change-email" type="button">Use a different email</button>
        </form>
        <p id="status" class="auth-status" role="status" aria-live="polite"></p>
        <a class="btn btn-primary hidden" id="request-access" href="__ACCESS_HREF__">__ACCESS_LABEL__</a>
        <hr class="divider" style="margin:4px 0">""" + links + "\n"
    card = (card.replace("__ACCESS_HREF__", "/institutions/request" if placement else "/request-access")
                .replace('class="btn btn-primary hidden" id="request-access"', 'class="btn btn-primary hidden" id="request-access" hidden' if admin else 'class="btn btn-primary hidden" id="request-access"')
                .replace("__ACCESS_LABEL__", "Request a placement team account" if placement else "Request access"))
    script = r"""
    const requestForm = document.getElementById('request-form');
    const verifyForm = document.getElementById('verify-form');
    const emailInput = document.getElementById('email');
    const verifyEmail = document.getElementById('verify-email');
    const status = document.getElementById('status');
    const sendButton = document.getElementById('send-otp');
""" + _EMAIL_CHECK_JS + r"""
    function showStep(two) {
      verifyForm.classList.toggle('hidden', !two);
      document.getElementById('step-1').classList.toggle('on', !two);
      document.getElementById('step-2').classList.toggle('on', two);
      sendButton.textContent = two ? 'Send a new code' : 'Send code';
      sendButton.className = two ? 'btn' : 'btn btn-primary';
      if (two) document.getElementById('otp').focus();
    }
    emailInput.addEventListener('input', () => emailInput.setCustomValidity(''));
    document.getElementById('change-email').addEventListener('click', () => { showStep(false); setStatus(''); emailInput.focus(); });
    requestForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!validateEmailField(emailInput)) {
        setStatus('Enter a valid email address like name@example.com.', 'bad');
        return;
      }
      sendButton.disabled = true;
      setStatus('Sending your code…');
      try {
        const response = await fetch('/api/auth/request-otp', { method: 'POST', body: new FormData(requestForm) });
        const payload = await UI.payloadOf(response);
        const accessLink = document.getElementById('request-access');
        accessLink.classList.add('hidden');
        if (!response.ok) {
          setStatus(payload.detail || 'Unable to send OTP.', 'bad');
          if (payload.access === 'request') {
            accessLink.classList.remove('hidden');
          }
          return;
        }
        verifyEmail.value = payload.email;
        showStep(true);
        setStatus(payload.dev_otp ? `OTP generated for local testing: ${payload.dev_otp}` : `OTP sent to ${payload.email}. It expires in a few minutes.`, 'good');
      } catch (_) {
        setStatus('Unable to reach the server. Check your connection and try again.', 'bad');
      } finally {
        sendButton.disabled = false;
      }
    });
"""
    if admin:
        return _auth_page(
            "Admin sign in", "Manage who uses Job Hunting Agent.",
            "Approve requests, open or close sign-in, and see everyone's details.",
            card, script, kind="admin",
        )
    if placement:
        return _auth_page(
            "Placement team sign in", "Run your college's placement drive.",
            "Invite your students, follow their progress and see who is ready for each opening.",
            card, script, kind="placement",
        )
    return _auth_page(
        "Sign in", "Find jobs that fit your resume.",
        "Score your resume, see matched openings and practise for the interview.",
        card, script,
    )


def _register_page() -> str:
    card = r"""
        <h2>Create your account</h2>
        <form id="register-form" novalidate>
          <label class="field" for="full-name"><span class="field-label">Full name <span class="req" aria-hidden="true">*</span></span><input id="full-name" name="name" type="text" autocomplete="name" maxlength="80" required autofocus></label>
          <label class="field" for="email"><span class="field-label">Email <span class="req" aria-hidden="true">*</span></span><input id="email" name="email" type="email" autocomplete="email" maxlength="254" pattern="^[^\s@]+@[^\s@]+\.[^\s@]{2,}$" required></label>
          <button class="btn btn-primary" id="register-submit" type="submit">Send verification link</button>
        </form>
        <p id="status" class="auth-status" role="status" aria-live="polite"></p>
        <a class="btn btn-primary hidden" id="request-access" href="/request-access">Request access</a>
        <a class="btn btn-quiet" href="/login">Back to sign in</a>
"""
    script = r"""
    const form = document.getElementById('register-form');
    const emailInput = document.getElementById('email');
    const status = document.getElementById('status');
""" + _EMAIL_CHECK_JS + r"""
    emailInput.addEventListener('input', () => emailInput.setCustomValidity(''));
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const nameInput = document.getElementById('full-name');
      if (!nameInput.value.trim()) {
        setStatus('Enter your full name.', 'bad');
        nameInput.focus();
        return;
      }
      if (!validateEmailField(emailInput)) {
        setStatus('Enter a valid email address like name@example.com.', 'bad');
        return;
      }
      const button = document.getElementById('register-submit');
      button.disabled = true;
      setStatus('Sending verification link…');
      try {
        const response = await fetch('/api/auth/register-email', { method: 'POST', body: new FormData(form) });
        const payload = await UI.payloadOf(response);
        if (!response.ok) {
          setStatus(payload.detail || 'Unable to request verification right now.', 'bad');
          if (payload.access === 'request') {
            const link = document.getElementById('request-access');
            link.classList.remove('hidden');
          }
          return;
        }
        setStatus(payload.message || 'Verification link sent. Check your inbox.', 'good');
      } catch (_) {
        setStatus('Unable to reach the server. Please try again.', 'bad');
      } finally {
        button.disabled = false;
      }
    });
"""
    return _auth_page(
        "Create account", "Find jobs that fit your resume.",
        "Confirm your email once. After that, you sign in with a code.",
        card, script,
    )


_ROLE_PICKER = """
          <fieldset class="field role-pick"><legend class="field-label">I am a <span class="req" aria-hidden="true">*</span></legend>
            <label class="check"><input type="radio" name="role" value="student" required> <span>Student</span></label>
            <label class="check"><input type="radio" name="role" value="teacher"> <span>Teacher</span></label>
            <label class="check"><input type="radio" name="role" value="placement"> <span>Placement staff</span></label>
          </fieldset>"""
_FORM_STYLE = """<style>
  .ux .role-pick { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 6px 20px; }
  .ux .role-pick legend { width: 100%; margin-bottom: 6px; }
  .ux .role-pick .check, .ux .auth-card .check { display: flex; gap: 8px; align-items: center; }
  .ux .auth-card form { display: grid; gap: 14px; }
  .ux .details-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; }
  .ux [data-for][hidden] { display: none; }
</style>"""


# Shows the fields for the chosen role: data-for lists the roles, space separated.
_ROLE_GROUPS_JS = r"""
    function showRole() {
      const role = (form.querySelector('input[name=role]:checked') || {}).value || '';
      form.querySelectorAll('[data-for]').forEach((group) => {
        const on = group.dataset.for.split(' ').includes(role);
        group.hidden = !on;
        group.querySelectorAll('input, textarea').forEach((input) => { input.disabled = !on; });
      });
    }
    form.addEventListener('change', (event) => { if (event.target.name === 'role') showRole(); });
"""


def _req(label: str) -> str:
    return f'<span class="field-label">{label} <span class="req" aria-hidden="true">*</span></span>'


def _request_access_page() -> str:
    card = r"""
        <h2>Request access</h2>
        <p class="muted">Job Hunting Agent is open by approval for now. Kairoz checks every request; you get an email when it is decided.</p>
        <form id="access-form" novalidate>
          <label class="field" for="email">""" + _req("Email") + r"""<input id="email" name="email" type="email" autocomplete="email" maxlength="254" required></label>
          <label class="field" for="name">""" + _req("Full name") + r"""<input id="name" name="name" autocomplete="name" maxlength="80" required></label>
          """ + _ROLE_PICKER + r"""
          <label class="field" for="mobile" data-for="student teacher" hidden>""" + _req("Mobile number") + r"""<input id="mobile" name="mobile" type="tel" autocomplete="tel" maxlength="20" required></label>
          <label class="field" for="organisation" data-for="student teacher" hidden>""" + _req("College or organisation") + r"""<input id="organisation" name="organisation" maxlength="120" required></label>
          <label class="field" for="institution" data-for="placement" hidden>""" + _req("Institution name") + r"""<input id="institution" name="organisation" maxlength="120" required></label>
          <label class="field" for="message"><span class="field-label">Message</span> <span class="field-hint">Optional</span><textarea id="message" name="message" rows="3" maxlength="500"></textarea></label>
          <button class="btn btn-primary" id="access-submit" type="submit">Send request</button>
        </form>
        <p id="status" class="auth-status" role="status" aria-live="polite"></p>
        <a class="btn btn-quiet" href="/login">Back to sign in</a>
""" + _FORM_STYLE
    script = r"""
    const form = document.getElementById('access-form');
    const emailInput = document.getElementById('email');
    const status = document.getElementById('status');
""" + _EMAIL_CHECK_JS + r"""
""" + _ROLE_GROUPS_JS + r"""
    showRole();
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!validateEmailField(emailInput)) { setStatus('Enter a valid email address.', 'bad'); return; }
      const data = Object.fromEntries(new FormData(form).entries());
      if (!data.role) { setStatus('Choose student, teacher or placement staff.', 'bad'); return; }
      const button = document.getElementById('access-submit');
      button.disabled = true;
      setStatus('Sending your request…');
      try {
        const response = await fetch('/api/access/request', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const payload = await UI.payloadOf(response);
        if (!response.ok) { setStatus(payload.detail || 'Your request could not be sent.', 'bad'); return; }
        form.classList.add('hidden');
        setStatus(payload.message, 'good');
      } catch (_) {
        setStatus('Unable to reach the server. Please try again.', 'bad');
      } finally {
        button.disabled = false;
      }
    });
"""
    return _auth_page("Request access", "Find jobs that fit your resume.",
                      "Access is by approval for now. Tell us who you are and Kairoz will get back to you.", card, script)


def _welcome_page(user_email: str) -> str:
    field = lambda key, label, extra="": (f'<label class="field" for="d-{key}">{_req(label)}'
                                          f'<input id="d-{key}" name="{key}" maxlength="120" required {extra}></label>')
    card = (r"""
        <h2>Your details</h2>
        <p class="muted">Fill these in once to start using Job Hunting Agent. Only Kairoz admins see them; you can change them later on Privacy &amp; my data.</p>
        <form id="details-form" novalidate>
          <label class="field"><span class="field-label">Email</span><input value='""" + html_escape(user_email, quote=True) + r"""' disabled></label>
          """ + _ROLE_PICKER + """
          <div class="details-grid">""" + field("name", "Full name", 'autocomplete="name" maxlength="80"') + """</div>
          <div class="details-grid" data-for="student teacher" hidden>""" + field("mobile", "Mobile number", 'type="tel" autocomplete="tel" maxlength="20"') + """</div>
          <div class="details-grid" data-for="placement" hidden>""" + field("institution", "Institution name") + """</div>
          <div class="details-grid" data-for="student" hidden>""" + field("course", "Course") + field("batch", "Batch", 'maxlength="40"')
            + field("specialisation", "Specialisation")
            + """<label class="field" for="d-cgpa"><span class="field-label">CGPA</span> <span class="field-hint">Optional, out of 10</span><input id="d-cgpa" name="cgpa" inputmode="decimal" maxlength="5"></label></div>
          <div class="details-grid" data-for="teacher" hidden>""" + field("subject", "Speciality or subject") + field("department", "Department")
            + field("experience_years", "Experience (years)", 'inputmode="decimal" maxlength="4"') + r"""</div>
          <button class="btn btn-primary" id="details-submit" type="submit">Save and continue</button>
        </form>
        <p id="status" class="auth-status" role="status" aria-live="polite"></p>
        <form method="post" action="/api/auth/logout"><button class="btn btn-quiet" type="submit">Sign out</button></form>
""" + _FORM_STYLE)
    script = r"""
    const form = document.getElementById('details-form');
    const status = document.getElementById('status');
    function setStatus(text, kind) { status.textContent = text; status.className = `auth-status ${kind || ''}`; }
""" + _ROLE_GROUPS_JS + r"""
    (async () => {
      try {
        const data = await (await fetch('/api/details', { credentials: 'same-origin' })).json();
        const values = data.details || {};
        Object.entries(values).forEach(([key, value]) => {
          if (key === 'role') { const radio = form.querySelector(`input[name=role][value="${value}"]`); if (radio) radio.checked = true; return; }
          const input = form.querySelector(`[name="${key}"]`);
          if (input && value) input.value = value;
        });
      } catch (_) { /* the form still works empty */ }
      showRole();
    })();
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(form).entries());
      if (!data.role) { setStatus('Choose student, teacher or placement staff.', 'bad'); return; }
      const button = document.getElementById('details-submit');
      button.disabled = true;
      setStatus('Saving…');
      try {
        const response = await fetch('/api/details', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const payload = await UI.payloadOf(response);
        if (!response.ok) { setStatus(payload.detail || 'Your details could not be saved.', 'bad'); return; }
        setStatus('Saved.', 'good');
        window.location.href = payload.next || '/';
      } catch (_) {
        setStatus('Unable to reach the server. Please try again.', 'bad');
      } finally {
        button.disabled = false;
      }
    });
"""
    return _auth_page("Your details", "Find jobs that fit your resume.",
                      "A few details about you, once. They help Kairoz support you and your college.", card, script)


# The two practice studios keep their own layout; only their colours move to the Kairoz teal palette.
_STUDIO_COLOURS = (
    ("url('/static/job-search-hero.png')", "#071a1a"),
    ("rgba(37,99,235,", "rgba(0,128,128,"), ("rgba(96,165,250,", "rgba(77,182,172,"),
    ("rgba(5, 14, 29,", "rgba(4, 22, 22,"), ("rgba(9, 22, 41,", "rgba(7, 28, 28,"),
    ("rgba(5,14,29,", "rgba(4,22,22,"), ("rgba(9,22,41,", "rgba(7,28,28,"),
    ("rgba(6,16,31,", "rgba(6,24,24,"), ("rgba(13, 25, 43,", "rgba(10, 34, 34,"), ("rgba(13,25,43,", "rgba(10,34,34,"),
    ("rgba(17, 31, 52,", "rgba(12, 40, 40,"), ("rgba(15, 29, 49,", "rgba(11, 38, 38,"),
    ("rgba(15,23,42,", "rgba(8,30,30,"), ("rgba(2,6,23,", "rgba(2,16,16,"), ("rgba(148,163,184,", "rgba(143,184,182,"),
    ("#2563eb", "#008080"), ("#1d4ed8", "#006666"), ("#175cd3", "#008080"), ("#1264d8", "#007a7a"),
    ("#0d8ce3", "#0a6d6b"), ("#0c4a6e", "#063f3e"), ("#38bdf8", "#4db6ac"), ("#60a5fa", "#5fc4bb"),
    ("#93c5fd", "#9ad8d2"), ("#bfdbfe", "#bfe6e2"), ("#dbeafe", "#dcf1ef"), ("#eaf2ff", "#e8f5f4"),
    ("#9ee7ff", "#a8ece4"), ("#0b1424", "#08201f"), ("#050b16", "#041312"), ("#0f172a", "#0a2423"),
    ("#111827", "#0d2625"), ("#1e293b", "#173634"), ("#1f2937", "#18302f"), ("#334155", "#2a4846"),
    ("#020617", "#021010"), ("#142033", "#0f2726"), ("#29405f", "#2b4a48"), ("#8ca0bd", "#93b3b1"),
    ("#152238", "#0f2726"), ("#eef6ff", "#eef7f6"), ("#cbd5e1", "#c7dbd9"), ("#e2e8f0", "#e0eceb"),
    ("Inter, ui-sans-serif", '"IBM Plex Sans", ui-sans-serif'),
)


def _studio_palette(page: str) -> str:
    from .pages import BRAND_MARK

    # The studios are dark rooms (camera, timer, questions); the shared stylesheet
    # they load for the top bar must use its dark tokens there.
    page = page.replace('<html lang="en">', '<html lang="en" data-theme="dark">', 1)
    head, sep, rest = page.partition("</style>")
    for old, new in _STUDIO_COLOURS:
        head = head.replace(old, new)
    from .pages import ASSET_VERSION

    page = head + sep + f'\n  <link rel="stylesheet" href="/static/ui/studio.css?v={ASSET_VERSION}">' + rest
    page = page.replace('<span class="brand-mark">JH</span><span>Mock Interview Agent · Virtual Interview Studio</span>',
                        f'<span class="brand-mark">{BRAND_MARK}</span><span>Mock interview</span>')
    page = page.replace('<span class="brand-mark">MT</span><span>Mock Test · Job-Specific Assessment</span>',
                        f'<span class="brand-mark">{BRAND_MARK}</span><span>Mock test</span>')
    return page.replace(".brand-mark { width:30px; height:30px; border-radius:50%; display:grid; place-items:center; background:#006666; color:#fff;",
                        ".brand-mark { width:30px; height:30px; display:grid; place-items:center; color:#5fc4bb;")


def _mock_interview_page(user_email: str) -> str:
    from .pages import practice_nav

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Virtual Mock Interview - Job Hunting Agent</title>
  <link rel="stylesheet" href="/static/ui/assessment_proctor.css?v=20261228">
  <style>
    :root {{ font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; --ink:#142033; --muted:#8ca0bd; --blue:#2563eb; --line:#29405f; --green:#22c55e; --gold:#f59e0b; --panel:rgba(13, 25, 43, .92); --panel2:rgba(17, 31, 52, .96); }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; min-height:100vh; color:#eef6ff; background: radial-gradient(circle at 50% 20%, rgba(37,99,235,.35), transparent 34%), linear-gradient(120deg, rgba(5, 14, 29, .95), rgba(9, 22, 41, .88)), url('/static/job-search-hero.png'); background-size: cover; background-attachment: fixed; }}
    .topbar {{ width:min(1360px, calc(100% - 36px)); margin:0 auto; padding:14px 0; display:flex; justify-content:space-between; gap:12px; align-items:center; color:#fff; }}
    .topbar a, .topbar button {{ min-height:36px; border:0; border-radius:7px; padding:8px 13px; font-weight:850; text-decoration:none; cursor:pointer; }}
    .topbar a {{ background:rgba(255,255,255,.94); color:#152238; }}
    .topbar form {{ margin:0; }}
    .topbar button {{ background:#175cd3; color:#fff; }}
    .user-chip {{ padding:8px 12px; border:1px solid rgba(255,255,255,.28); border-radius:999px; background:rgba(255,255,255,.11); font-size:13px; font-weight:800; }}
    main {{ width:min(1360px, calc(100% - 36px)); margin:6px auto 36px; }}
    .studio-shell {{ border:1px solid rgba(148,163,184,.35); border-radius:10px; background:rgba(6,16,31,.82); box-shadow:0 30px 90px rgba(0,0,0,.45); overflow:hidden; }}
    .studio-top {{ display:flex; justify-content:space-between; gap:12px; align-items:center; min-height:48px; padding:10px 14px; background:#0b1424; border-bottom:1px solid rgba(148,163,184,.26); }}
    .brand {{ display:flex; align-items:center; gap:10px; font-weight:950; }}
    .brand-mark {{ width:30px; height:30px; border-radius:50%; display:grid; place-items:center; background:#1d4ed8; color:#fff; }}
    .session-stats {{ display:flex; flex-wrap:wrap; gap:14px; color:#cbd5e1; font-size:13px; font-weight:800; }}
    .session-stats strong {{ color:#fff; }}
    .interview-grid {{ display:grid; grid-template-columns:300px minmax(380px,1fr) 330px; gap:12px; min-height:650px; padding:12px; }}
    .room-panel {{ border:1px solid rgba(148,163,184,.32); border-radius:8px; background:var(--panel); box-shadow:inset 0 1px 0 rgba(255,255,255,.05); overflow:hidden; }}
    .panel-head {{ display:flex; justify-content:space-between; align-items:center; gap:10px; padding:12px 14px; border-bottom:1px solid rgba(148,163,184,.22); background:rgba(15, 29, 49, .9); }}
    .panel-title {{ margin:0; font-size:15px; color:#dbeafe; }}
    .pill {{ display:inline-flex; min-height:24px; align-items:center; padding:4px 8px; border-radius:999px; background:rgba(37,99,235,.18); color:#bfdbfe; border:1px solid rgba(96,165,250,.35); font-size:12px; font-weight:900; }}
    .question-body {{ padding:14px; }}
    .question-text {{ margin:10px 0 0; color:#fff; font-size:17px; line-height:1.45; font-weight:800; }}
    .code-box {{ margin-top:14px; min-height:180px; padding:12px; border-radius:7px; background:#050b16; color:#9ee7ff; border:1px solid rgba(148,163,184,.26); font:12px/1.55 ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; white-space:pre-wrap; }}
    .stage {{ position:relative; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:650px; background:linear-gradient(180deg,#1264d8,#0d8ce3 48%,#0c4a6e); }}
    .stage::before {{ content:""; position:absolute; inset:0; background-image:linear-gradient(rgba(255,255,255,.16) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.12) 1px, transparent 1px); background-size:70px 70px; opacity:.22; }}
    .stage-logo {{ position:absolute; inset:22px; display:grid; grid-template-columns:repeat(3,1fr); gap:28px; opacity:.18; color:#fff; font-weight:950; font-size:20px; pointer-events:none; }}
    .agent-avatar {{ position:relative; width:min(380px, 76%); aspect-ratio:1; border-radius:50%; background:linear-gradient(135deg,#334155,#0f172a); background-image:url('/static/ai-interviewer-sarah.png'); background-size:cover; background-position:center; box-shadow:0 30px 70px rgba(0,0,0,.42), 0 0 0 14px rgba(15,23,42,.45); border:8px solid rgba(255,255,255,.22); overflow:hidden; }}
    .agent-avatar::after {{ content:""; position:absolute; inset:0; border-radius:inherit; box-shadow:inset 0 -42px 70px rgba(15,23,42,.28), inset 0 0 0 1px rgba(255,255,255,.18); pointer-events:none; }}
    .agent-badge {{ position:relative; margin-top:-26px; padding:9px 16px; border-radius:999px; background:rgba(2,6,23,.82); border:1px solid rgba(255,255,255,.22); color:#fff; font-weight:900; text-align:center; }}
    .agent-badge small {{ display:block; margin-top:2px; color:#bfdbfe; font-size:11px; }}
    .stage-controls {{ position:absolute; left:50%; bottom:18px; transform:translateX(-50%); display:flex; gap:10px; align-items:center; padding:8px; border-radius:999px; background:rgba(2,6,23,.6); border:1px solid rgba(255,255,255,.2); }}
    button, .button {{ border:0; border-radius:7px; min-height:40px; padding:10px 13px; font-weight:900; cursor:pointer; text-decoration:none; display:inline-flex; align-items:center; justify-content:center; }}
    .primary {{ background:var(--blue); color:#fff; }}
    .dark {{ background:#1f2937; color:#fff; }}
    .ghost {{ background:#eaf2ff; color:#175cd3; }}
    .danger {{ background:#dc2626; color:#fff; }}
    .warn {{ background:#f59e0b; color:#111827; }}
    button:disabled {{ opacity:.55; cursor:not-allowed; }}
    .right-stack {{ display:grid; grid-template-rows:185px minmax(330px,1fr); gap:12px; }}
    .camera-card {{ position:relative; background:#020617; }}
    video {{ width:100%; height:100%; object-fit:cover; display:block; background:#111827; }}
    .camera-placeholder {{ position:absolute; inset:0; display:grid; place-items:center; padding:16px; color:#cbd5e1; text-align:center; background:linear-gradient(135deg,#0f172a,#1e293b); }}
    .camera-placeholder.warn {{ background:rgba(15,23,42,.72); color:#fde68a; font-weight:700; box-shadow:inset 0 0 0 2px #f59e0b; }}
    .camera-label {{ position:absolute; left:10px; bottom:10px; padding:5px 8px; border-radius:999px; background:rgba(2,6,23,.78); color:#fff; font-size:12px; font-weight:900; }}
    .answer-area {{ display:flex; flex-direction:column; min-height:0; }}
    .mic-orb {{ width:58px; height:58px; margin:16px auto 10px; border-radius:50%; display:grid; place-items:center; color:#fff; background:radial-gradient(circle,#38bdf8,#2563eb); box-shadow:0 0 0 10px rgba(37,99,235,.14); font-weight:950; }}
    label {{ display:block; font-weight:850; color:#dbeafe; margin:10px 14px 6px; }}
    select, textarea {{ width:100%; border:1px solid rgba(148,163,184,.45); border-radius:7px; padding:10px 11px; font:inherit; color:#eef6ff; background:rgba(15,23,42,.88); }}
    textarea {{ min-height:210px; resize:vertical; line-height:1.45; }}
    .answer-pad {{ padding:0 14px 14px; }}
    .code-answer {{ padding:10px 14px 0; }}
    .editor-toolbar {{ display:grid; grid-template-columns:minmax(0,1fr) 150px; gap:10px; align-items:end; margin-bottom:8px; }}
    .editor-toolbar label {{ margin:0 0 6px; }}
    .editor-note {{ margin:0; color:#cbd5e1; font-size:12px; line-height:1.4; }}
    .code-editor {{ min-height:280px; resize:vertical; tab-size:2; white-space:pre; overflow:auto; color:#dbeafe; background:#050b16; font:13px/1.55 ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    .transcript-code {{ margin:8px 0 0; max-height:260px; overflow:auto; padding:10px; border:1px solid rgba(148,163,184,.25); border-radius:6px; color:#dbeafe; background:#050b16; font:12px/1.5 ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; white-space:pre; }}
    .language-chip {{ display:inline-flex; margin-top:5px; color:#93c5fd; font-size:11px; font-weight:850; }}
    .button-row {{ display:flex; flex-wrap:wrap; gap:9px; margin-top:12px; }}
    .setup-panel {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin:12px; padding:14px; border:1px solid rgba(148,163,184,.3); border-radius:8px; background:rgba(15,23,42,.72); }}
    .setup-panel h2 {{ margin:0; font-size:18px; }}
    .setup-panel p {{ margin:6px 0 0; color:#cbd5e1; line-height:1.45; }}
    .setup-actions {{ display:flex; align-items:end; gap:10px; flex-wrap:wrap; }}
    .progress {{ height:9px; border-radius:999px; background:#1e293b; overflow:hidden; }}
    .progress > span {{ display:block; height:100%; width:0%; background:#38bdf8; transition:width .2s ease; }}
    .stat-grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin:12px; }}
    .stat {{ border:1px solid rgba(148,163,184,.3); border-radius:8px; padding:10px; background:rgba(15,23,42,.75); }}
    .stat strong {{ display:block; font-size:24px; color:#fff; }}
    .stat span, .muted {{ color:#cbd5e1; }}
    .transcript {{ display:grid; gap:10px; max-height:270px; overflow:auto; padding:12px; }}
    .turn {{ border:1px solid rgba(148,163,184,.28); border-radius:8px; padding:11px; background:rgba(15,23,42,.72); color:#e5edf8; }}
    .turn strong {{ display:block; margin-bottom:6px; color:#fff; }}
    .score {{ display:grid; grid-template-columns:140px minmax(0,1fr); gap:16px; align-items:center; }}
    .score-circle {{ width:118px; height:118px; border-radius:50%; display:grid; place-items:center; background:conic-gradient(#38bdf8 calc(var(--score,0) * 1%), #1e293b 0); }}
    .score-circle span {{ width:88px; height:88px; border-radius:50%; display:grid; place-items:center; background:#0f172a; color:#fff; font-size:30px; font-weight:950; }}
    .report-meta {{ margin-top:5px; color:#93c5fd; font-size:12px; font-weight:850; }}
    .feedback-columns {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:18px; margin-top:20px; }}
    .feedback-list {{ margin:10px 0 0; padding-left:22px; }}
    .feedback-list li {{ margin:7px 0; line-height:1.4; }}
    .report-section {{ margin-top:22px; padding-top:18px; border-top:1px solid rgba(148,163,184,.25); }}
    .rubric-list {{ display:grid; gap:10px; margin-top:12px; }}
    .rubric-row {{ display:grid; grid-template-columns:150px minmax(0,1fr) 45px; gap:10px; align-items:center; }}
    .rubric-track {{ height:9px; border-radius:999px; background:#1e293b; overflow:hidden; }}
    .rubric-track span {{ display:block; height:100%; background:#38bdf8; }}
    .rubric-value {{ color:#fff; font-weight:900; text-align:right; }}
    .plan-list {{ display:grid; gap:0; margin-top:12px; }}
    .plan-step {{ display:grid; grid-template-columns:34px minmax(0,1fr); gap:12px; padding:14px 0; border-bottom:1px solid rgba(148,163,184,.2); }}
    .plan-step:last-child {{ border-bottom:0; }}
    .plan-number {{ width:30px; height:30px; border-radius:50%; display:grid; place-items:center; background:#2563eb; color:#fff; font-weight:900; }}
    .plan-step h4 {{ margin:0 0 5px; color:#fff; }}
    .plan-step p {{ margin:4px 0; line-height:1.45; }}
    .answer-review {{ padding:11px 0; border-bottom:1px solid rgba(148,163,184,.2); }}
    .answer-review summary {{ cursor:pointer; color:#fff; font-weight:850; }}
    .answer-review p {{ line-height:1.45; }}
    .hidden {{ display:none !important; }}
    .notice {{ margin-top:12px; padding:10px; border:1px solid rgba(245,158,11,.5); border-radius:8px; color:#fde68a; background:rgba(120,53,15,.28); }}
    @media (max-width: 1100px) {{ .interview-grid, .setup-panel, .feedback-columns {{ grid-template-columns:1fr; }} .right-stack {{ grid-template-rows:auto; }} .stage {{ min-height:480px; }} .topbar {{ width:min(100% - 28px, 760px); flex-wrap:wrap; }} main {{ width:min(100% - 28px, 760px); }} .stat-grid {{ grid-template-columns:1fr; }} }}
    @media (max-width: 620px) {{ .score {{ grid-template-columns:1fr; }} .rubric-row {{ grid-template-columns:115px minmax(0,1fr) 38px; }} }}
  </style>
</head>
<body>
  {practice_nav("mock-interview", user_email)}
  <main>
    <section class="studio-shell">
      <header class="studio-top">
        <div class="brand"><span class="brand-mark">JH</span><span>Mock Interview Agent · Virtual Interview Studio</span></div>
        <div class="session-stats"><span>Elapsed <strong id="timer">00:00</strong></span><span>Progress <strong id="progress-label">0/0</strong></span><span>Voice <strong id="accent-label">Indian English</strong></span></div>
      </header>
      <section class="setup-panel">
        <div>
          <h2>Interview Setup</h2>
          <p>Pick a job lead to practise for that exact role, then choose accent, length, and camera.</p>
          <label for="job-select">Job lead</label>
          <select id="job-select"><option value="">General practice (profile roles)</option></select>
        </div>
        <div>
          <label for="region">Interviewer accent</label>
          <select id="region">
            <option value="India">Indian English</option>
            <option value="United States">American English</option>
            <option value="United Kingdom">British English</option>
            <option value="Australia">Australian English</option>
            <option value="Canada">Canadian English</option>
            <option value="Singapore">Singapore English</option>
          </select>
          <button id="preview-accent" class="ghost" type="button" disabled>Preview voice</button>
          <p id="voice-availability" role="status" aria-live="polite">Checking regional voices...</p>
        </div>
        <div>
          <label for="question-limit">Interview length</label>
          <select id="question-limit">
            <option value="standard">Standard - 8 balanced questions</option>
            <option value="quick">Quick confidence round - 5 foundation questions</option>
            <option value="deep">Deep practice - 10 advanced questions</option>
          </select>
        </div>
        <div class="setup-actions">
          <button id="camera-btn" class="ghost" type="button">Check Camera &amp; Microphone</button>
          <button id="start-btn" class="primary" type="button">Start Interview</button>
          <button id="stop-btn" class="danger hidden" type="button">End</button>
          <p id="camera-check-status" class="muted" role="status" aria-live="polite" style="flex-basis:100%;margin:0">Check your camera and microphone before starting.</p>
        </div>
        <p class="muted">Starting requires camera, microphone, one visible face, adequate lighting, and fullscreen. Two warnings are allowed; a third confirmed violation stops the interview. Camera checks run locally; event names and warning counts are saved, not video or audio.</p>
        <p id="quota-note" class="muted" role="status" style="margin:8px 0 0;font-size:13px"></p>
      </section>
      <div class="progress"><span id="progress-bar"></span></div>
      <section class="interview-grid">
        <aside class="room-panel">
          <div class="panel-head"><h2 class="panel-title">Current Question</h2><span id="question-count-pill" class="pill">Ready</span></div>
          <div class="question-body">
            <span id="category" class="pill">Interview</span>
            <p id="question-text" class="question-text">Start the interview to receive the first role-specific question.</p>
            <div id="code-box" class="code-box">Interview context will adapt to your target roles and skills.\n\nDetected focus areas:\n- Loading profile signals...</div>
            <div class="notice">Tip: answer with situation, technical action, tradeoff, and measurable result.</div>
          </div>
        </aside>
        <section class="room-panel stage">
          <div class="stage-logo"><span>Job Hunt</span><span>ATS</span><span>Mock</span><span>Data</span><span>Career</span><span>Agent</span></div>
          <div class="agent-avatar" aria-label="AI interviewer avatar"></div>
          <div class="agent-badge">AI Interviewer - Sarah<small id="agent-status">Ready to begin a professional mock interview.</small></div>
          <div class="stage-controls">
            <button id="speak-btn" class="ghost" type="button" disabled>Replay</button>
            <button id="record-btn" class="primary" type="button" disabled>Record</button>
          </div>
        </section>
        <aside class="right-stack">
          <section class="room-panel camera-card">
            <video id="camera-preview" autoplay muted playsinline></video>
            <div id="camera-placeholder" class="camera-placeholder">Camera and microphone checks are required before starting.</div>
            <span class="camera-label">Your video</span>
          </section>
          <section class="room-panel answer-area">
            <div class="panel-head"><h2 id="answer-panel-title" class="panel-title">Your Answer</h2><span id="recording-state" class="pill">Idle</span></div>
            <div id="spoken-answer">
              <div class="mic-orb">MIC</div>
              <label for="answer">Response transcript</label>
              <div class="answer-pad">
              <textarea id="answer" placeholder="Speak after clicking Record, or type your answer here. Use examples, technical depth, and measurable impact."></textarea>
              </div>
            </div>
            <div id="code-answer" class="code-answer hidden">
              <div class="editor-toolbar">
                <div>
                  <label for="code-editor">Code response</label>
                  <p class="editor-note">Coding problems: press Run sample tests to check your code. It runs only in your browser.</p>
                </div>
                <div>
                  <label for="code-language">Language</label>
                  <select id="code-language">
                    <option value="sql">SQL</option><option value="python">Python</option><option value="cpp">C++</option><option value="c">C</option>
                    <option value="java">Java</option><option value="javascript">JavaScript</option><option value="typescript">TypeScript</option>
                    <option value="csharp">C#</option><option value="go">Go</option><option value="rust">Rust</option>
                    <option value="php">PHP</option><option value="ruby">Ruby</option><option value="kotlin">Kotlin</option>
                    <option value="swift">Swift</option><option value="scala">Scala</option><option value="r">R</option>
                    <option value="shell">Shell</option><option value="html">HTML/CSS</option><option value="dart">Dart</option>
                    <option value="matlab">MATLAB</option><option value="perl">Perl</option><option value="lua">Lua</option>
                    <option value="graphql">GraphQL</option><option value="mongodb">MongoDB Query</option><option value="plaintext">Other / Plain text</option>
                  </select>
                </div>
              </div>
              <textarea id="code-editor" class="code-editor" aria-label="Code response editor" autocomplete="off" autocapitalize="off" spellcheck="false" wrap="off" placeholder="Write your solution here..."></textarea>
            </div>
            <div class="answer-pad">
              <div class="button-row">
                <button id="save-btn" class="primary" type="button" disabled>Submit & Next</button>
                <button id="clear-btn" class="dark" type="button">Clear</button>
              </div>
            </div>
          </section>
        </aside>
      </section>
      <section id="scorecard" class="room-panel hidden" style="margin:12px;padding:16px"></section>
      <section class="room-panel" style="margin:12px">
        <div class="panel-head"><h2 class="panel-title">Interview Transcript</h2><span class="pill">User specific</span></div>
        <div id="transcript" class="transcript"></div>
      </section>
      <section id="history" class="room-panel" style="margin:12px;padding:14px"></section>
    </section>
  </main>
  <script src="/static/code_runner.js"></script>
  <script src="/static/interview_coding.js"></script>
  <script src="/static/ui/assessment_proctor.js?v=20261207"></script>
  <script>
    const startBtn = document.getElementById('start-btn');
    const stopBtn = document.getElementById('stop-btn');
    const speakBtn = document.getElementById('speak-btn');
    const recordBtn = document.getElementById('record-btn');
    const saveBtn = document.getElementById('save-btn');
    const clearBtn = document.getElementById('clear-btn');
    const cameraBtn = document.getElementById('camera-btn');
    const region = document.getElementById('region');
    const previewAccent = document.getElementById('preview-accent');
    const voiceAvailability = document.getElementById('voice-availability');
    let accentCatalog = null;
    let previewGeneration = 0;
    let previewAudio = null;
    let previewUrl = null;
    const questionLimit = document.getElementById('question-limit');
    const answer = document.getElementById('answer');
    const spokenAnswer = document.getElementById('spoken-answer');
    const codeAnswer = document.getElementById('code-answer');
    const codeEditor = document.getElementById('code-editor');
    const codeLanguage = document.getElementById('code-language');
    const answerPanelTitle = document.getElementById('answer-panel-title');
    const questionText = document.getElementById('question-text');
    const category = document.getElementById('category');
    const codeBox = document.getElementById('code-box');
    const statusText = document.getElementById('agent-status');
    const timer = document.getElementById('timer');
    const progressLabel = document.getElementById('progress-label');
    const progressBar = document.getElementById('progress-bar');
    const accentLabel = document.getElementById('accent-label');
    const transcript = document.getElementById('transcript');
    const scorecard = document.getElementById('scorecard');
    const historyPanel = document.getElementById('history');
    const jobSelect = document.getElementById('job-select');
    const questionCountPill = document.getElementById('question-count-pill');
    const recordingState = document.getElementById('recording-state');
    const cameraPreview = document.getElementById('camera-preview');
    const cameraPlaceholder = document.getElementById('camera-placeholder');
    const cameraCheckStatus = document.getElementById('camera-check-status');
    let session = null;
    let activeIndex = 0;
    let answers = [];
    let startedAt = null;
    let timerId = null;
    let recognition = null;
    let recognitionActive = false;
    let recognitionBase = '';
    let recognitionRestartTimer = null;
    const proctored = new AssessmentProctor(cameraPreview, (message) => {{
      if (message === 'terminated') {{
        session = null;
        setInterviewActive(false);
        startBtn.disabled = true;
        statusText.textContent = 'Assessment stopped after the third warning. This attempt cannot continue.';
      }} else statusText.textContent = message;
      if (!session && message !== 'terminated') cameraCheckStatus.textContent = message;
    }}, () => cameraPlaceholder.classList.add('hidden'));
    let cameraReady = false;
    let finishing = false;
    let interviewerAudio = null;
    function escapeHtml(value) {{
      return String(value).replace(/[&<>"']/g, (char) => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}}[char]));
    }}
    function formatTime(seconds) {{
      const mins = String(Math.floor(seconds / 60)).padStart(2, '0');
      const secs = String(seconds % 60).padStart(2, '0');
      return `${{mins}}:${{secs}}`;
    }}
    function tickTimer() {{
      if (!startedAt) return;
      timer.textContent = formatTime(Math.floor((Date.now() - startedAt) / 1000));
    }}
    function stopCamera() {{
      proctored.stop();
      cameraReady = false;
      cameraPlaceholder.textContent = 'Camera and microphone checks are required before starting.';
      cameraPlaceholder.classList.remove('hidden', 'warn');
      cameraBtn.textContent = 'Check Camera & Microphone';
      cameraCheckStatus.textContent = 'Check your camera and microphone before starting.';
    }}
    async function enableCamera() {{
      cameraBtn.disabled = true;
      cameraReady = false;
      cameraCheckStatus.textContent = 'Connecting to camera and microphone...';
      cameraPlaceholder.textContent = 'Connecting to your camera and microphone…';
      cameraPlaceholder.classList.remove('warn');
      try {{
        await proctored.enable();
        cameraReady = true;
        cameraPlaceholder.classList.add('hidden');
        cameraPlaceholder.classList.remove('warn');
        cameraBtn.textContent = 'Recheck Devices';
      }} catch (error) {{
        cameraReady = false;
        const message = error.message || 'Camera and microphone check failed.';
        cameraCheckStatus.textContent = message;
        // The reason is shown over the camera preview, where the user is looking.
        cameraPlaceholder.textContent = message;
        cameraPlaceholder.classList.add('warn');
        cameraPlaceholder.classList.remove('hidden');
        if (proctored.stream?.getVideoTracks().some(track => track.readyState === 'live')) {{
          cameraBtn.textContent = 'Recheck Devices';
        }}
      }}
      finally {{ cameraBtn.disabled = false; }}
    }}
    function preferredVoice(voiceProfile) {{
      const voices = window.speechSynthesis ? window.speechSynthesis.getVoices() : [];
      const targetLanguage = String(voiceProfile?.lang || '').toLowerCase().replace('_', '-');
      const hints = (voiceProfile?.female_voice_hints || []).map((hint) => hint.toLowerCase());
      const maleHints = (voiceProfile?.male_voice_hints || []).map((hint) => hint.toLowerCase());
      const exactVoices = voices.filter((voice) => String(voice.lang || '').toLowerCase().replace('_', '-') === targetLanguage);
      const knownFemaleExact = exactVoices.find((voice) => {{
        const name = String(voice.name || '').toLowerCase();
        return hints.some((hint) => name.includes(hint)) && !maleHints.some((hint) => name.includes(hint));
      }});
      if (knownFemaleExact) return knownFemaleExact;
      return null;
    }}
    async function waitForVoices() {{
      if (!window.speechSynthesis || window.speechSynthesis.getVoices().length) return;
      await new Promise((resolve) => {{
        const timeout = setTimeout(resolve, 1200);
        window.speechSynthesis.addEventListener('voiceschanged', () => {{ clearTimeout(timeout); resolve(); }}, {{ once: true }});
      }});
    }}
    async function speak(text, questionId) {{
      if (session?.tts_provider === 'azure') {{
        try {{
          if (interviewerAudio) interviewerAudio.pause();
          const response = await fetch('/api/mock-interview/speech', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{session_id: session.session_id, question_id: questionId}})
          }});
          if (response.ok) {{
            const audioUrl = URL.createObjectURL(await response.blob());
            interviewerAudio = new Audio(audioUrl);
            interviewerAudio.addEventListener('ended', () => URL.revokeObjectURL(audioUrl), {{once:true}});
            accentLabel.textContent = `${{session.accent}} · Sarah neural`;
            await interviewerAudio.play();
            return;
          }}
        }} catch (error) {{
          statusText.textContent = 'Neural speech was unavailable; trying an installed browser voice.';
        }}
      }}
      if (!window.speechSynthesis || !session) return;
      window.speechSynthesis.cancel();
      const voice = preferredVoice(session.voice);
      if (!voice) {{
        speakBtn.disabled = true;
        accentLabel.textContent = `${{session.accent}} · compatible voice unavailable`;
        statusText.textContent = `The ${{session.accent}} interviewer voice isn't available right now. You can read each question on screen.`;
        return;
      }}
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = session.voice.lang;
      utterance.voice = voice;
      utterance.rate = 0.92;
      utterance.pitch = 1;
      accentLabel.textContent = `${{session.accent}} · ${{voice.name}}`;
      window.speechSynthesis.speak(utterance);
    }}
    function renderQuestion() {{
      const item = session.questions[activeIndex];
      category.textContent = item.category;
      questionText.textContent = item.question;
      answer.value = '';
      codeEditor.value = '';
      recognitionBase = '';
      setAnswerMode(item);
      const total = session.questions.length;
      questionCountPill.textContent = `${{activeIndex + 1}}/${{total}}`;
      progressLabel.textContent = `${{Math.min(activeIndex + 1, total)}}/${{total}}`;
      progressBar.style.width = `${{Math.round((activeIndex / total) * 100)}}%`;
      codeBox.textContent = `Focus: ${{item.tag || item.category}}\n\nPrompt type: ${{item.category}}\n\nListen fully, pause, then answer with a real project example.`;
      window.InterviewCoding?.render(item);
      statusText.textContent = `Question ${{activeIndex + 1}} of ${{total}} · Listening...`;
      speak(item.question, item.id);
    }}
    function renderTranscript() {{
      transcript.innerHTML = answers.map((item, index) => `
        <article class="turn">
          <strong>Q${{index + 1}}. ${{escapeHtml(item.question)}}</strong>
          ${{item.answer_type === 'code'
            ? `<span class="language-chip">${{escapeHtml(languageLabel(item.code_language))}}</span><pre class="transcript-code"><code>${{escapeHtml(item.answer || 'No code submitted.')}}</code></pre>`
            : `<div>${{escapeHtml(item.answer || 'No answer captured.')}}</div>`}}
        </article>
      `).join('') || '<div class="turn">No answers captured yet.</div>';
    }}
    function languageLabel(value) {{
      const option = [...codeLanguage.options].find((item) => item.value === value);
      return option ? option.textContent : 'Code';
    }}
    function setAnswerMode(item) {{
      const codeMode = item?.answer_mode === 'code';
      spokenAnswer.classList.toggle('hidden', codeMode);
      codeAnswer.classList.toggle('hidden', !codeMode);
      answerPanelTitle.textContent = codeMode ? 'Code Answer' : 'Your Answer';
      recordingState.textContent = codeMode ? 'Editor' : 'Idle';
      recordBtn.disabled = codeMode || !session;
      if (codeMode) {{
        const supported = [...codeLanguage.options].some((option) => option.value === item.editor_language);
        codeLanguage.value = supported ? item.editor_language : 'plaintext';
        codeEditor.focus();
      }}
    }}
    function setInterviewActive(active) {{
      startBtn.disabled = active;
      cameraBtn.disabled = active;
      region.disabled = active;
      jobSelect.disabled = active;
      previewAccent.disabled = active || !accentCatalog;
      stopBtn.classList.toggle('hidden', !active);
      speakBtn.disabled = !active || (session?.tts_provider !== 'azure' && !preferredVoice(session?.voice || {{}}));
      recordBtn.disabled = !active || session?.questions?.[activeIndex]?.answer_mode === 'code';
      saveBtn.disabled = !active;
      if (!active) updateAccentAvailability();
    }}
    let interviewJobs = [];
    let jobsLoaded = false;
    function selectedInterviewJob() {{
      return jobSelect.value === '' ? null : interviewJobs[Number(jobSelect.value)];
    }}
    async function loadQuestions() {{
      const job = selectedInterviewJob();
      const query = job ? `?job_id=${{encodeURIComponent(job.job_id)}}&run_id=${{encodeURIComponent(job.run_id || 0)}}` : '';
      const response = await fetch('/api/mock-interview/questions' + query);
      const payload = await response.json();
      if (!response.ok) {{
        statusText.textContent = payload.detail || 'Unable to load interview context.';
        return;
      }}
      if (!jobsLoaded) {{
        jobsLoaded = true;
        interviewJobs = payload.jobs || [];
        jobSelect.innerHTML = '<option value="">General practice (profile roles)</option>' + interviewJobs.map((item, index) =>
          `<option value="${{index}}">${{escapeHtml(item.title)}}${{item.company ? ' · ' + escapeHtml(item.company) : ''}}${{item.match_score ? ' · ' + item.match_score + '% match' : ''}}</option>`).join('');
        const wanted = new URLSearchParams(window.location.search).get('job');
        const index = wanted ? interviewJobs.findIndex((item) => item.job_id === wanted) : -1;
        if (index >= 0) {{
          jobSelect.value = String(index);
          return loadQuestions();
        }}
      }}
      const nl = String.fromCharCode(10);
      const levelNames = {{ entry: 'Entry level (0-2 years)', mid: 'Mid level (2-5 years)', senior: 'Senior (5+ years)' }};
      const coding = payload.coding_slots || {{}};
      const levelLine = `Level: ${{levelNames[payload.level] || 'Mid level'}}${{coding.standard ? ` · coding problems: ${{coding.quick}} quick / ${{coding.standard}} standard / ${{coding.deep}} deep` : ''}}`;
      if (payload.job) {{
        const lines = [`Job-specific interview: ${{payload.job.title}}${{payload.job.company ? ' at ' + payload.job.company : ''}}`, levelLine];
        if (payload.job.skills.length) lines.push('', 'Skills the role needs that you can show:', ...payload.job.skills.slice(0, 8).map((item) => `- ${{item}}`));
        if (payload.job.gaps.length) lines.push('', 'Gaps to prepare for:', ...payload.job.gaps.map((item) => `- ${{item}}`));
        if (payload.job.responsibilities.length) lines.push('', 'From the posting:', ...payload.job.responsibilities.map((item) => `- ${{item}}`));
        if (!payload.job.has_description) lines.push('', 'The portal did not share a full description, so questions use the job title and skills.');
        codeBox.textContent = lines.join(nl);
        return;
      }}
      const focusAreas = [...(payload.roles || []), ...(payload.skills || []).slice(0, 7)];
      const focusLines = focusAreas.length
        ? focusAreas.map((item) => `- ${{item}}`)
        : ['- Add target roles and skills on the dashboard.'];
      codeBox.textContent = [levelLine, '', 'Detected focus areas:', ...focusLines].join(nl);
    }}
    jobSelect.addEventListener('change', loadQuestions);
    async function loadHistory() {{
      const response = await fetch('/api/mock-interview/history');
      if (!response.ok) return;
      const payload = await response.json();
      const sessions = payload.sessions || [];
      historyPanel.innerHTML = `<h3>Recent Interviews</h3>` + (sessions.length ? sessions.map((item) => `
        <div class="turn" style="margin-top:10px">
          <strong>${{escapeHtml(item.job_title || 'General practice')}} · ${{item.score || 0}}/100</strong>
          <span class="muted">${{escapeHtml(item.company ? item.company + ' · ' : '')}}${{escapeHtml(item.accent)}}</span>
          <span class="muted">${{escapeHtml(item.completed_at || item.started_at || '')}}</span>
        </div>
      `).join('') : '<p class="muted">No completed interviews yet.</p>');
    }}
    async function loadQuota() {{
      const note = document.getElementById('quota-note');
      try {{
        const response = await fetch('/api/usage');
        if (!response.ok) return;
        const usage = ((await response.json()).usage || {{}}).mock_interview;
        if (!usage) return;
        note.textContent = usage.message;
        if (!usage.unlimited && usage.remaining === 0) startBtn.disabled = true;
      }} catch (error) {{
        note.textContent = '';
      }}
    }}
    async function startInterview() {{
      if (!cameraReady) {{
        const message = 'Check your camera and microphone first. Click Check Camera & Microphone, allow access, and keep your face in view.';
        cameraCheckStatus.textContent = message;
        // Shown inside the camera box, where the user's face should appear.
        cameraPlaceholder.textContent = message;
        cameraPlaceholder.classList.add('warn');
        cameraPlaceholder.classList.remove('hidden');
        cameraPlaceholder.scrollIntoView({{ block: 'nearest', behavior: 'smooth' }});
        return;
      }}
      try {{ await proctored.enterFullscreen(); }}
      catch (error) {{ statusText.textContent = error.message || 'Fullscreen is required.'; return; }}
      stopAccentPreview();
      region.disabled = true;
      jobSelect.disabled = true;
      previewAccent.disabled = true;
      startBtn.disabled = true;
      try {{
      const response = await fetch('/api/mock-interview/start', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{region: region.value, interview_mode: questionLimit.value, job_id: selectedInterviewJob()?.job_id || '', run_id: selectedInterviewJob()?.run_id || 0, proctor_ready: true}})
      }});
      const payload = await response.json();
      if (!response.ok) {{
        statusText.textContent = payload.detail || 'Unable to start interview.';
        setInterviewActive(false);
        loadQuota();
        if (document.fullscreenElement) await document.exitFullscreen();
        return;
      }}
      if (payload.usage) document.getElementById('quota-note').textContent = payload.usage.message;
      await waitForVoices();
      session = payload;
      proctored.activate('mock_interview', session.session_id);
      activeIndex = 0;
      answers = [];
      startedAt = Date.now();
      clearInterval(timerId);
      timerId = setInterval(tickTimer, 1000);
      tickTimer();
      accentLabel.textContent = session.accent;
      setInterviewActive(true);
      scorecard.classList.add('hidden');
      renderTranscript();
      renderQuestion();
      }} catch (error) {{
        statusText.textContent = 'Unable to start interview. Please retry.';
        setInterviewActive(false);
        if (document.fullscreenElement) await document.exitFullscreen();
      }}
    }}
    function setupRecognition() {{
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Recognition) return null;
      const rec = new Recognition();
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 3;
      rec.lang = session ? session.voice.lang : 'en-IN';
      rec.onresult = (event) => {{
        let finalText = '';
        let interimText = '';
        for (let i = 0; i < event.results.length; i++) {{
          const segment = event.results[i][0].transcript.trim();
          if (event.results[i].isFinal) finalText += `${{segment}} `;
          else interimText += `${{segment}} `;
        }}
        answer.value = [recognitionBase, finalText.trim(), interimText.trim()].filter(Boolean).join(' ').replace(/\\s+/g, ' ').trim();
      }};
      rec.onerror = (event) => {{
        if (event.error === 'no-speech') return;
        if (event.error !== 'aborted') {{
          recognitionActive = false;
          statusText.textContent = `Microphone recognition stopped (${{event.error}}). Your captured text is preserved and you can continue typing.`;
        }}
      }};
      rec.onend = () => {{
        recognitionBase = answer.value.trim();
        if (recognitionActive) {{
          recordingState.textContent = 'Listening · pause-safe';
          clearTimeout(recognitionRestartTimer);
          recognitionRestartTimer = setTimeout(() => {{
            if (!recognitionActive) return;
            recognition = setupRecognition();
            try {{ recognition.start(); }} catch (error) {{ recognitionActive = false; }}
          }}, 250);
        }} else {{
          recordBtn.textContent = 'Record';
          recordingState.textContent = 'Idle';
          recognition = null;
        }}
      }};
      return rec;
    }}
    function recordAnswer() {{
      if (recognitionActive) {{
        recognitionActive = false;
        clearTimeout(recognitionRestartTimer);
        recognition.stop();
        recordBtn.textContent = 'Record';
        recordingState.textContent = 'Idle';
        return;
      }}
      recognition = setupRecognition();
      if (!recognition) {{
        statusText.textContent = 'Speech recognition is not available in this browser. Type your answer and continue.';
        return;
      }}
      recognitionBase = answer.value.trim();
      recognitionActive = true;
      recordBtn.textContent = 'Stop';
      recordingState.textContent = 'Listening · pause-safe';
      recognition.start();
    }}
    async function saveAnswer(next = true) {{
      if (!session) return;
      if (recognition) {{
        recognitionActive = false;
        clearTimeout(recognitionRestartTimer);
        recognition.stop();
      }}
      const item = session.questions[activeIndex];
      const codeMode = item.answer_mode === 'code';
      const response = codeMode ? codeEditor.value.trim() : answer.value.trim();
      answers.push({{
        question_id: item.id,
        category: item.category,
        question: item.question,
        answer: response,
        answer_type: codeMode ? 'code' : 'text',
        code_language: codeMode ? codeLanguage.value : '',
        test_results: codeMode ? (window.InterviewCoding?.results(item.id) || null) : null,
      }});
      renderTranscript();
      if (next && activeIndex < session.questions.length - 1) {{
        activeIndex += 1;
        renderQuestion();
      }} else {{
        await finishInterview();
      }}
    }}
    async function finishInterview() {{
      if (!session || finishing) return;
      finishing = true;
      // The answers are final from here: leaving fullscreen while the scorecard
      // is built is not a monitoring violation.
      proctored.suspend();
      clearInterval(timerId);
      progressBar.style.width = '100%';
      setInterviewActive(false);
      statusText.textContent = 'Interview completed. Building your performance scorecard.';
      let response = null;
      let payload = {{}};
      try {{
        response = await fetch('/api/mock-interview/complete', {{
          method: 'POST',
          headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{session_id: session.session_id, questions: session.questions, answers}})
        }});
        payload = await response.json().catch(() => ({{}}));
      }} catch (error) {{
        response = null;
      }}
      finishing = false;
      if (!response || !response.ok) {{
        statusText.textContent = (payload && payload.detail) || 'Unable to save interview. Check your connection and click End again.';
        if (response && response.status === 409) {{
          // The attempt is no longer active on the server; it cannot be resumed.
          stopCamera();
          session = null;
          return;
        }}
        setInterviewActive(true);
        timerId = setInterval(tickTimer, 1000);
        proctored.resume();
        return;
      }}
      stopCamera();
      renderScorecard(payload.scorecard);
      loadHistory();
      loadQuota();
    }}
    function renderScorecard(card) {{
      scorecard.classList.remove('hidden');
      const list = (items) => (items || []).map((item) => `<li>${{escapeHtml(item)}}</li>`).join('');
      const rubric = Object.entries(card.rubric || {{}}).map(([name, value]) => `
        <div class="rubric-row">
          <span>${{escapeHtml(name)}}</span>
          <div class="rubric-track" aria-hidden="true"><span style="width:${{Math.max(0, Math.min(100, Number(value) || 0))}}%"></span></div>
          <span class="rubric-value">${{escapeHtml(value)}}</span>
        </div>`).join('');
      const plan = (card.preparation_plan || []).map((step, index) => `
        <div class="plan-step">
          <span class="plan-number">${{index + 1}}</span>
          <div>
            <h4>${{escapeHtml(step.title || step.focus)}}</h4>
            <p>${{escapeHtml(step.action)}}</p>
            <p class="muted"><strong>Practice:</strong> ${{escapeHtml(step.practice)}} <strong>Target:</strong> ${{escapeHtml(step.target)}}</p>
          </div>
        </div>`).join('');
      const answerReview = (card.answers || []).map((item, index) => `
        <details class="answer-review">
          <summary>Question ${{index + 1}} · ${{escapeHtml(item.category)}} · ${{escapeHtml(item.score)}}/100</summary>
          <p><strong>${{escapeHtml(item.question)}}</strong></p>
          <p class="muted">${{escapeHtml(item.answered === false ? 'No answer submitted.' : item.answer_type === 'code' ? 'Code response · ' + (item.code_language || 'plain text') : item.answer || 'No answer submitted.')}}</p>
          ${{(item.improvements || []).length ? `<ul class="feedback-list">${{list(item.improvements)}}</ul>` : ''}}
          ${{window.InterviewCoding ? window.InterviewCoding.reviewHtml(item, escapeHtml) : ''}}
        </details>`).join('');
      scorecard.innerHTML = `
        <div class="score">
          <div class="score-circle" style="--score:${{card.score || 0}}"><span>${{card.score || 0}}</span></div>
          <div>
            <h2>${{card.answered ? `${{escapeHtml(card.confidence)}} interview readiness` : 'No answers recorded'}}</h2>
            <p class="muted">${{escapeHtml(card.summary)}}</p>
            <div class="report-meta">${{escapeHtml(card.answered || 0)}} of ${{escapeHtml(card.question_count || 0)}} answered</div>
          </div>
        </div>
        <div class="feedback-columns">
          <div><h3>Strengths</h3><ul class="feedback-list">${{list(card.strengths)}}</ul></div>
          <div><h3>Weaknesses</h3><ul class="feedback-list">${{list(card.weaknesses)}}</ul></div>
          <div><h3>Improvement areas</h3><ul class="feedback-list">${{list(card.improvement_areas || card.improvements)}}</ul></div>
        </div>
        <section class="report-section"><h3>Performance dimensions</h3><div class="rubric-list">${{rubric}}</div></section>
        <section class="report-section"><h3>Preparation plan for your next interview</h3><div class="plan-list">${{plan}}</div></section>
        <section class="report-section"><h3>Answer review</h3>${{answerReview}}</section>
        <p class="muted" style="margin-top:16px">See how your scores change day by day and week by week in <a href="/progress?job=${{encodeURIComponent(session?.job?.job_id || '')}}" style="color:#93c5fd">Progress Reports</a>.</p>
      `;
      if (session?.session_id) window.InterviewCoding?.renderRating(scorecard, session.session_id);
      statusText.textContent = 'Scorecard ready. Review your transcript and practice again when ready.';
    }}
    startBtn.addEventListener('click', startInterview);
    stopBtn.addEventListener('click', () => finishInterview());
    speakBtn.addEventListener('click', () => session && speak(session.questions[activeIndex].question, session.questions[activeIndex].id));
    recordBtn.addEventListener('click', recordAnswer);
    saveBtn.addEventListener('click', () => saveAnswer(true));
    clearBtn.addEventListener('click', () => {{
      if (session?.questions?.[activeIndex]?.answer_mode === 'code') codeEditor.value = '';
      else {{ answer.value = ''; recognitionBase = ''; }}
    }});
    codeEditor.addEventListener('keydown', (event) => {{
      if (event.key !== 'Tab') return;
      event.preventDefault();
      const start = codeEditor.selectionStart;
      const end = codeEditor.selectionEnd;
      codeEditor.setRangeText('  ', start, end, 'end');
    }});
    cameraBtn.addEventListener('click', enableCamera);
    function stopAccentPreview() {{
      previewGeneration += 1;
      if (previewAudio) previewAudio.pause();
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewAudio = null;
      previewUrl = null;
      window.speechSynthesis?.cancel();
    }}
    function selectedAccent() {{
      return accentCatalog?.accents.find((item) => item.region === region.value);
    }}
    function updateAccentAvailability() {{
      const selected = selectedAccent();
      if (!selected || region.disabled) return;
      const browserVoice = preferredVoice(selected);
      const available = accentCatalog.tts_provider === 'azure' || browserVoice;
      previewAccent.disabled = !available;
      voiceAvailability.textContent = accentCatalog.tts_provider === 'azure'
        ? `${{selected.label}} · Sarah · Voice ready`
        : browserVoice ? `${{selected.label}} · ${{browserVoice.name}}`
        : `${{selected.label}} voice isn't available on this device. Questions are still shown as text.`;
    }}
    async function loadAccentCatalog() {{
      try {{
        const response = await fetch('/api/mock-interview/accents');
        if (!response.ok) throw new Error('Unable to load regional voices.');
        accentCatalog = await response.json();
        await waitForVoices();
        updateAccentAvailability();
      }} catch (error) {{ voiceAvailability.textContent = error.message; }}
    }}
    previewAccent.addEventListener('click', async () => {{
      stopAccentPreview();
      const generation = previewGeneration;
      const selected = selectedAccent();
      if (!selected || region.disabled) return;
      previewAccent.disabled = true;
      voiceAvailability.textContent = `Preparing ${{selected.label}} preview...`;
      try {{
        if (accentCatalog.tts_provider === 'azure') {{
          const response = await fetch('/api/mock-interview/speech/preview', {{
            method: 'POST', headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{region: selected.region}})
          }});
          if (!response.ok) throw new Error('Regional voice preview unavailable. Please retry.');
          const audio = await response.blob();
          if (generation !== previewGeneration) return;
          previewUrl = URL.createObjectURL(audio);
          previewAudio = new Audio(previewUrl);
          previewAudio.addEventListener('ended', () => {{
            if (generation === previewGeneration) stopAccentPreview();
          }}, {{once: true}});
          await previewAudio.play();
        }} else {{
          const voice = preferredVoice(selected);
          if (!voice) throw new Error('No matching regional female voice is installed.');
          const utterance = new SpeechSynthesisUtterance(accentCatalog.preview_text);
          utterance.voice = voice;
          utterance.lang = selected.lang;
          utterance.rate = 0.92;
          window.speechSynthesis.speak(utterance);
        }}
        if (generation === previewGeneration) updateAccentAvailability();
      }} catch (error) {{
        if (generation === previewGeneration) voiceAvailability.textContent = error.message;
      }} finally {{
        if (generation === previewGeneration && !region.disabled) previewAccent.disabled = false;
      }}
    }});
    region.addEventListener('change', () => {{
      stopAccentPreview();
      accentLabel.textContent = region.options[region.selectedIndex].text;
      updateAccentAvailability();
    }});
    window.speechSynthesis?.addEventListener('voiceschanged', updateAccentAvailability);
    window.addEventListener('pagehide', stopAccentPreview);
    loadAccentCatalog();
    renderTranscript();
    loadQuestions();
    loadHistory();
    loadQuota();
  </script>
</body>
</html>"""

def _mock_test_page(user_email: str) -> str:
    from .pages import practice_nav

    page = _MOCK_TEST_PAGE.replace("__PRACTICE_NAV__", practice_nav("mock-test", user_email))
    return _studio_palette(page.replace("__USER_EMAIL__", _escape_html(user_email)))


_MOCK_TEST_PAGE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mock Test - Job Hunting Agent</title>
  <link rel="stylesheet" href="/static/ui/assessment_proctor.css?v=20261228">
  <style>
    :root { font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; --blue:#2563eb; --green:#22c55e; --red:#ef4444; --amber:#f59e0b; --line:rgba(148,163,184,.3); --panel:rgba(13,25,43,.92); --muted:#9fb1cc; }
    * { box-sizing: border-box; }
    body { margin:0; min-height:100vh; color:#eef6ff; background: radial-gradient(circle at 50% 15%, rgba(37,99,235,.32), transparent 36%), linear-gradient(120deg, rgba(5,14,29,.96), rgba(9,22,41,.9)), url('/static/job-search-hero.png'); background-size:cover; background-attachment:fixed; }
    .topbar { width:min(1240px, calc(100% - 32px)); margin:0 auto; padding:14px 0; display:flex; justify-content:space-between; gap:12px; align-items:center; flex-wrap:wrap; }
    .topbar nav { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
    .topbar a, .topbar button { min-height:36px; border:0; border-radius:7px; padding:8px 13px; font-weight:850; text-decoration:none; cursor:pointer; font-size:14px; }
    .topbar a { background:rgba(255,255,255,.94); color:#152238; }
    .topbar form { margin:0; }
    .topbar button { background:#175cd3; color:#fff; }
    .user-chip { padding:8px 12px; border:1px solid rgba(255,255,255,.28); border-radius:999px; background:rgba(255,255,255,.11); font-size:13px; font-weight:800; }
    main { width:min(1240px, calc(100% - 32px)); margin:4px auto 40px; }
    .shell { border:1px solid var(--line); border-radius:10px; background:rgba(6,16,31,.86); box-shadow:0 30px 90px rgba(0,0,0,.45); overflow:hidden; }
    .shell-top { display:flex; justify-content:space-between; gap:12px; align-items:center; flex-wrap:wrap; min-height:52px; padding:10px 16px; background:#0b1424; border-bottom:1px solid var(--line); }
    .brand { display:flex; align-items:center; gap:10px; font-weight:950; }
    .brand-mark { width:30px; height:30px; border-radius:50%; display:grid; place-items:center; background:#1d4ed8; color:#fff; font-size:13px; }
    .top-stats { display:flex; flex-wrap:wrap; gap:16px; color:#cbd5e1; font-size:13px; font-weight:800; }
    .top-stats strong { color:#fff; font-variant-numeric:tabular-nums; }
    .top-stats .low { color:#fca5a5; }
    .view { padding:18px; }
    .hidden { display:none !important; }
    h1, h2, h3 { margin:0; }
    h2 { font-size:20px; }
    h3 { font-size:15px; color:#dbeafe; }
    p { line-height:1.5; }
    .muted { color:var(--muted); }
    .card { border:1px solid var(--line); border-radius:9px; background:var(--panel); padding:16px; }
    .setup-grid { display:grid; grid-template-columns:minmax(0,1.35fr) minmax(0,1fr); gap:16px; }
    label.field { display:block; font-weight:850; color:#dbeafe; margin:14px 0 6px; font-size:14px; }
    select { width:100%; min-height:42px; border:1px solid rgba(148,163,184,.45); border-radius:7px; padding:9px 11px; font:inherit; color:#eef6ff; background:rgba(15,23,42,.9); }
    .chips { display:flex; flex-wrap:wrap; gap:6px; margin-top:10px; min-height:26px; }
    .chip { display:inline-flex; align-items:center; min-height:24px; padding:3px 9px; border-radius:999px; background:rgba(37,99,235,.18); border:1px solid rgba(96,165,250,.35); color:#bfdbfe; font-size:12px; font-weight:850; }
    .segmented { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; }
    .segmented button { min-height:58px; border-radius:8px; border:1px solid rgba(148,163,184,.4); background:rgba(15,23,42,.85); color:#e2e8f0; font:inherit; font-weight:850; cursor:pointer; padding:8px; }
    .segmented button small { display:block; color:var(--muted); font-weight:700; font-size:12px; margin-top:2px; }
    .segmented button[aria-pressed="true"] { border-color:#60a5fa; background:rgba(37,99,235,.28); box-shadow:inset 0 0 0 1px #60a5fa; }
    .btn { border:0; border-radius:7px; min-height:42px; padding:10px 15px; font:inherit; font-weight:900; cursor:pointer; text-decoration:none; display:inline-flex; align-items:center; justify-content:center; gap:6px; }
    .btn.primary { background:var(--blue); color:#fff; }
    .btn.ghost { background:rgba(255,255,255,.08); color:#e2e8f0; border:1px solid var(--line); }
    .btn.success { background:#16a34a; color:#fff; }
    .btn.warn { background:var(--amber); color:#111827; }
    .btn:disabled { opacity:.55; cursor:not-allowed; }
    .actions { display:flex; flex-wrap:wrap; gap:10px; margin-top:18px; align-items:center; }
    .rules { margin:10px 0 0; padding-left:18px; color:#cbd5e1; font-size:14px; line-height:1.6; }
    .notice { margin-top:12px; padding:10px 12px; border-radius:8px; background:rgba(245,158,11,.12); border:1px solid rgba(245,158,11,.4); color:#fde68a; font-size:14px; }
    .error { background:rgba(239,68,68,.12); border-color:rgba(239,68,68,.45); color:#fecaca; }
    table { width:100%; border-collapse:collapse; font-size:14px; }
    th, td { text-align:left; padding:9px 8px; border-bottom:1px solid rgba(148,163,184,.18); vertical-align:top; }
    th { color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.04em; }
    td button { background:none; border:0; color:#93c5fd; font:inherit; font-weight:850; cursor:pointer; padding:0; }
    .test-grid { display:grid; grid-template-columns:minmax(0,1fr) 290px; gap:16px; }
    .q-meta { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
    .pill { display:inline-flex; min-height:24px; align-items:center; padding:3px 9px; border-radius:999px; font-size:12px; font-weight:900; border:1px solid rgba(96,165,250,.35); background:rgba(37,99,235,.18); color:#bfdbfe; }
    .pill.easy { background:rgba(34,197,94,.15); border-color:rgba(34,197,94,.4); color:#bbf7d0; }
    .pill.medium { background:rgba(245,158,11,.14); border-color:rgba(245,158,11,.4); color:#fde68a; }
    .pill.hard { background:rgba(239,68,68,.14); border-color:rgba(239,68,68,.4); color:#fecaca; }
    .pill.ai { background:rgba(168,85,247,.16); border-color:rgba(168,85,247,.45); color:#e9d5ff; }
    .q-text { margin:14px 0 16px; font-size:18px; line-height:1.5; font-weight:800; white-space:pre-wrap; }
    .q-text code, .q-code { font-family:ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    .code-block { margin:0 0 16px; padding:12px 14px; border-radius:8px; border:1px solid rgba(148,163,184,.35); background:#050b16; color:#dbeafe; font:13px/1.55 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space:pre; overflow:auto; max-height:360px; }
    .pill.code { background:rgba(14,165,233,.16); border-color:rgba(14,165,233,.45); color:#bae6fd; }
    .report-q { margin-top:8px; background:none; border:0; color:#93c5fd; font:inherit; font-size:12px; font-weight:800; cursor:pointer; padding:0; }
    .options { display:grid; gap:10px; }
    .option { display:grid; grid-template-columns:34px minmax(0,1fr); gap:10px; align-items:center; width:100%; text-align:left; min-height:52px; padding:10px 12px; border-radius:8px; border:1px solid rgba(148,163,184,.4); background:rgba(15,23,42,.85); color:#e2e8f0; font:inherit; font-size:15px; cursor:pointer; white-space:pre-wrap; }
    .option:hover { border-color:#60a5fa; }
    .option .letter { width:30px; height:30px; border-radius:50%; display:grid; place-items:center; background:rgba(148,163,184,.18); font-weight:900; }
    .option[aria-checked="true"] { border-color:#60a5fa; background:rgba(37,99,235,.28); box-shadow:inset 0 0 0 1px #60a5fa; }
    .option[aria-checked="true"] .letter { background:var(--blue); color:#fff; }
    .q-nav { display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px; margin-top:18px; }
    .palette { display:grid; grid-template-columns:repeat(5,1fr); gap:7px; margin-top:12px; }
    .palette button { min-height:38px; border-radius:7px; border:1px solid rgba(148,163,184,.4); background:rgba(15,23,42,.85); color:#e2e8f0; font:inherit; font-weight:900; cursor:pointer; position:relative; }
    .palette button.answered { background:rgba(34,197,94,.22); border-color:rgba(34,197,94,.6); }
    .palette button.marked::after { content:""; position:absolute; top:4px; right:4px; width:7px; height:7px; border-radius:50%; background:var(--amber); }
    .palette button.current { box-shadow:0 0 0 2px #60a5fa; }
    .legend { display:grid; gap:6px; margin-top:14px; font-size:13px; color:#cbd5e1; }
    .legend span::before { content:""; display:inline-block; width:11px; height:11px; border-radius:3px; margin-right:7px; vertical-align:-1px; background:rgba(15,23,42,.85); border:1px solid rgba(148,163,184,.4); }
    .legend .l-answered::before { background:rgba(34,197,94,.4); border-color:rgba(34,197,94,.7); }
    .legend .l-marked::before { background:var(--amber); border-color:var(--amber); border-radius:50%; }
    .kbd { font-size:12px; color:var(--muted); margin-top:12px; line-height:1.5; }
    .result-head { display:grid; grid-template-columns:200px minmax(0,1fr); gap:20px; align-items:center; }
    .ring { width:180px; height:180px; border-radius:50%; display:grid; place-items:center; background:conic-gradient(var(--ring-color, var(--blue)) calc(var(--pct) * 1%), rgba(148,163,184,.18) 0); }
    .ring-inner { width:142px; height:142px; border-radius:50%; background:#0b1424; display:grid; place-items:center; text-align:center; }
    .ring-inner strong { display:block; font-size:34px; font-variant-numeric:tabular-nums; }
    .ring-inner span { color:var(--muted); font-size:13px; font-weight:800; }
    .verdict { margin-top:10px; padding:12px 14px; border-radius:9px; border:1px solid; font-weight:800; }
    .verdict.ready { background:rgba(34,197,94,.12); border-color:rgba(34,197,94,.45); color:#bbf7d0; }
    .verdict.almost { background:rgba(245,158,11,.12); border-color:rgba(245,158,11,.45); color:#fde68a; }
    .verdict.prepare { background:rgba(239,68,68,.12); border-color:rgba(239,68,68,.45); color:#fecaca; }
    .verdict small { display:block; margin-top:4px; font-weight:650; color:#e2e8f0; }
    .stats { display:grid; grid-template-columns:repeat(5, minmax(0,1fr)); gap:10px; margin-top:16px; }
    .stat { border:1px solid var(--line); border-radius:8px; padding:12px; background:rgba(15,23,42,.7); }
    .stat span { display:block; color:var(--muted); font-size:12px; font-weight:850; text-transform:uppercase; letter-spacing:.04em; }
    .stat strong { display:block; margin-top:4px; font-size:22px; font-variant-numeric:tabular-nums; }
    .result-grid { display:grid; grid-template-columns:minmax(0,1.3fr) minmax(0,1fr); gap:16px; margin-top:16px; }
    .bar-row { margin-top:12px; }
    .bar-row .bar-label { display:flex; justify-content:space-between; gap:8px; font-size:14px; font-weight:800; }
    .bar { height:9px; margin-top:6px; border-radius:999px; background:rgba(148,163,184,.18); overflow:hidden; }
    .bar i { display:block; height:100%; border-radius:inherit; background:var(--blue); }
    .bar i.strong { background:var(--green); }
    .bar i.developing { background:var(--amber); }
    .bar i.weak { background:var(--red); }
    .tip { margin:6px 0 0; color:#cbd5e1; font-size:13px; line-height:1.45; }
    ul.plain { margin:8px 0 0; padding-left:18px; line-height:1.6; color:#e2e8f0; font-size:14px; }
    .filters { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
    .filters button { min-height:32px; padding:6px 11px; border-radius:999px; border:1px solid var(--line); background:rgba(15,23,42,.85); color:#e2e8f0; font:inherit; font-size:13px; font-weight:850; cursor:pointer; }
    .filters button[aria-pressed="true"] { background:rgba(37,99,235,.3); border-color:#60a5fa; }
    .review-item { margin-top:12px; padding:14px; border-radius:9px; border:1px solid var(--line); background:rgba(15,23,42,.7); }
    .review-item.correct { border-left:4px solid var(--green); }
    .review-item.incorrect { border-left:4px solid var(--red); }
    .review-item.unanswered { border-left:4px solid var(--amber); }
    .review-q { margin:10px 0; font-weight:800; white-space:pre-wrap; line-height:1.5; }
    .review-opt { padding:7px 10px; margin-top:6px; border-radius:7px; border:1px solid rgba(148,163,184,.25); font-size:14px; white-space:pre-wrap; }
    .review-opt.right { border-color:rgba(34,197,94,.6); background:rgba(34,197,94,.14); }
    .review-opt.wrong { border-color:rgba(239,68,68,.6); background:rgba(239,68,68,.14); }
    .review-opt b { margin-right:6px; }
    .explain { margin:10px 0 0; color:#cbd5e1; font-size:14px; line-height:1.5; }
    @media (max-width: 900px) { .setup-grid, .test-grid, .result-grid, .result-head { grid-template-columns:1fr; } .stats { grid-template-columns:repeat(2, minmax(0,1fr)); } .ring { margin:0 auto; } }
    @media (max-width: 520px) { .segmented { grid-template-columns:1fr; } .palette { grid-template-columns:repeat(6,1fr); } .q-text { font-size:16px; } }
  </style>
</head>
<body>
  __PRACTICE_NAV__
  <main>
    <section class="shell">
      <header class="shell-top">
        <div class="brand"><span class="brand-mark">MT</span><span>Mock Test · Job-Specific Assessment</span></div>
        <div class="top-stats" id="top-stats"><span>Multiple-choice questions tailored to your job leads</span></div>
      </header>

      <section id="setup-view" class="view">
        <div class="setup-grid">
          <div class="card">
            <h2>Set up your test</h2>
            <p class="muted">Pick a job lead and the test is built from its required skills, the skills you matched, and its Additional Skills, plus aptitude and reasoning questions used in screening rounds.</p>
            <label class="field" for="job-select">Job lead</label>
            <select id="job-select"><option value="">Loading your job leads…</option></select>
            <div class="chips" id="job-skills" aria-live="polite"></div>
            <label class="field">Test length</label>
            <div class="segmented" id="length-group" role="group" aria-label="Test length">
              <button type="button" data-length="quick" aria-pressed="false">Quick<small>10 questions · ~13 min</small></button>
              <button type="button" data-length="standard" aria-pressed="true">Standard<small>20 questions · ~25 min</small></button>
              <button type="button" data-length="full" aria-pressed="false">Full<small>30 questions · ~38 min</small></button>
            </div>
            <label class="field" for="difficulty-select">Difficulty</label>
            <select id="difficulty-select">
              <option value="mixed">Mixed - matched to your experience (recommended)</option>
              <option value="easy">Mostly easy</option>
              <option value="medium">Mostly medium</option>
              <option value="hard">Mostly hard</option>
            </select>
            <div class="actions">
              <button type="button" class="btn ghost" id="test-camera-check">Check Camera &amp; Microphone</button>
              <button type="button" class="btn primary" id="start-button">Start Mock Test</button>
              <span class="muted" id="setup-status"></span>
            </div>
            <div id="test-camera-slot"><div class="assessment-camera-box" id="test-camera-box"><video class="assessment-camera" id="test-camera" autoplay muted playsinline></video><div class="assessment-camera-message" id="test-camera-message" role="status" aria-live="polite">Click Check Camera &amp; Microphone to see your camera here.</div></div></div>
            <p class="muted">Camera, microphone, one visible face, adequate lighting, and fullscreen are required. Two warnings are allowed; a third confirmed violation stops the assessment. By starting, you agree to local camera checks; event names and warning counts are saved, not video or audio.</p>
            <p class="muted" id="quota-note" role="status" style="margin:8px 0 0;font-size:13px"></p>
            <div id="setup-error" class="notice error hidden" role="alert"></div>
          </div>
          <div class="card">
            <h3>How it works</h3>
            <ul class="rules">
              <li>One correct answer per question; no negative marking.</li>
              <li>The test submits automatically when time is up.</li>
              <li>Move between questions freely and mark any for review.</li>
              <li>Your answers are saved in this browser; a stopped attempt cannot resume.</li>
              <li>Answers and explanations are shown only after you submit.</li>
              <li>Each retake prefers questions you have not seen before.</li>
              <li>Technical jobs include code questions: predict the output, spot the bug, estimate complexity. Every code answer is verified by running it.</li>
              <li>The difficulty mix you choose is applied exactly; your daily and weekly trends are in <a href="/progress" style="color:#93c5fd">Progress Reports</a>.</li>
            </ul>
            <h3 style="margin-top:18px">Recent tests</h3>
            <div id="history" class="muted" style="margin-top:8px">No completed tests yet.</div>
          </div>
        </div>
      </section>

      <section id="test-view" class="view hidden">
        <div class="test-grid">
          <div class="card">
            <div class="q-meta" id="q-meta"></div>
            <div class="q-text" id="q-text"></div>
            <pre class="code-block hidden" id="q-code" aria-label="Code for this question"></pre>
            <div class="options" id="q-options" role="radiogroup" aria-labelledby="q-text"></div>
            <div class="q-nav">
              <div class="actions" style="margin:0">
                <button type="button" class="btn ghost" id="prev-button">← Previous</button>
                <button type="button" class="btn ghost" id="mark-button">Mark for review</button>
                <button type="button" class="btn ghost" id="clear-button">Clear answer</button>
              </div>
              <button type="button" class="btn primary" id="next-button">Next →</button>
            </div>
          </div>
          <aside class="card">
            <h3 id="test-title">Questions</h3>
            <p class="muted" id="test-subtitle" style="margin:4px 0 0; font-size:13px"></p>
            <div id="test-camera-active-slot"></div>
            <div class="palette" id="palette"></div>
            <div class="legend"><span class="l-answered">Answered</span><span>Not answered</span><span class="l-marked">Marked for review</span></div>
            <div class="actions"><button type="button" class="btn success" id="submit-button" style="width:100%">Submit Test</button></div>
            <p class="error hidden" id="submit-error" role="alert" style="margin:8px 0 0"></p>
            <p class="kbd">Shortcuts: 1–4 or A–D to answer · ← → to move · M to mark</p>
          </aside>
        </div>
      </section>

      <section id="result-view" class="view hidden">
        <div class="card">
          <div class="result-head">
            <div class="ring" id="score-ring" style="--pct:0"><div class="ring-inner"><div><strong id="score-percent">0%</strong><span id="score-fraction">0/0 correct</span></div></div></div>
            <div>
              <h2 id="result-title">Scorecard</h2>
              <p class="muted" id="result-subtitle" style="margin:6px 0 0"></p>
              <div class="verdict" id="verdict"></div>
            </div>
          </div>
          <div class="stats" id="stats"></div>
        </div>
        <div class="result-grid">
          <div class="card">
            <h3>Topic breakdown</h3>
            <div id="topic-breakdown"></div>
          </div>
          <div class="card">
            <h3>Difficulty breakdown</h3>
            <div id="difficulty-breakdown"></div>
            <h3 style="margin-top:18px">Strengths</h3>
            <ul class="plain" id="strengths"></ul>
            <h3 style="margin-top:18px">Focus next</h3>
            <ul class="plain" id="weak-areas"></ul>
          </div>
        </div>
        <div class="card hidden" id="ai-review-card" style="margin-top:16px">
          <h3>Review of your mistakes</h3>
          <p class="muted" id="ai-review-intro">Why each answer was wrong and what to revise.</p>
          <div id="ai-review"></div>
          <div class="actions" style="margin-top:10px"><button type="button" class="btn" id="ai-review-button">Review my mistakes</button></div>
        </div>
        <div class="card" style="margin-top:16px">
          <h3>Answer review</h3>
          <div class="filters" id="review-filters">
            <button type="button" data-filter="all" aria-pressed="true">All</button>
            <button type="button" data-filter="incorrect" aria-pressed="false">Incorrect</button>
            <button type="button" data-filter="unanswered" aria-pressed="false">Unanswered</button>
            <button type="button" data-filter="correct" aria-pressed="false">Correct</button>
          </div>
          <div id="review-list"></div>
        </div>
        <div class="actions">
          <button type="button" class="btn primary" id="retake-button">Retake with new questions</button>
          <button type="button" class="btn ghost" id="new-test-button">Choose another job</button>
          <a class="btn ghost" href="/mock-interview">Practise the interview</a>
          <a class="btn ghost" href="/">Back to Dashboard</a>
        </div>
      </section>
    </section>
  </main>
  <script src="/static/ui/assessment_proctor.js?v=20261207"></script>
  <script>
    const LETTERS = ['A', 'B', 'C', 'D'];
    const state = { options: null, length: 'standard', test: null, current: 0, answers: {}, marked: {}, seconds: {}, enteredAt: 0, deadline: 0, timerId: 0, submitting: false, filter: 'all', lastSetup: null };
    const $ = (id) => document.getElementById(id);
    let cameraReady = false;
    // Messages about the camera check are shown inside the camera box itself,
    // where the user is already looking, instead of at the bottom of the page.
    function cameraMessage(message, warn = false) {
      const box = $('test-camera-message');
      box.textContent = message || '';
      box.classList.toggle('hidden', !message);
      box.classList.toggle('warn', Boolean(message) && warn);
      box.setAttribute('role', warn ? 'alert' : 'status');
      if (message && warn) $('test-camera-box').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    const proctored = new AssessmentProctor($('test-camera'), (message) => {
      if (message === 'terminated') {
        if (state.test) clearProgress(state.test.test_id);
        state.test = null;
        cameraReady = false;
        clearInterval(state.timerId);
        $('test-view').querySelectorAll('button').forEach(button => button.disabled = true);
        $('setup-status').textContent = 'Assessment stopped after the third warning. This attempt cannot continue.';
      } else if (!state.test) {
        // Before the test starts, check progress belongs in the camera box.
        cameraMessage(cameraReady ? '' : message, false);
      } else $('setup-status').textContent = message;
    }, () => cameraMessage(''));
    function escapeHtml(value) {
      return String(value ?? '').replace(/[&<>"']/g, (ch) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;'}[ch]));
    }
    function formatTime(total) {
      const value = Math.max(0, Math.round(total));
      const minutes = Math.floor(value / 60);
      const seconds = String(value % 60).padStart(2, '0');
      return `${minutes}:${seconds}`;
    }
    function storageKey(id) { return `mock-test-${id}`; }
    function saveProgress() {
      if (!state.test) return;
      try { localStorage.setItem(storageKey(state.test.test_id), JSON.stringify({ answers: state.answers, marked: state.marked, seconds: state.seconds, current: state.current })); } catch (error) { /* storage unavailable */ }
    }
    function loadProgress(id) {
      try { return JSON.parse(localStorage.getItem(storageKey(id)) || 'null'); } catch (error) { return null; }
    }
    function clearProgress(id) { try { localStorage.removeItem(storageKey(id)); } catch (error) { /* ignore */ } }
    async function api(url, options = {}) {
      const response = await fetch(url, { credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, ...options });
      if (response.status === 401) { window.location.href = '/login'; throw new Error('Please sign in again.'); }
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
      return data;
    }
    // ---------- Review of this attempt (optional)
    let aiState = null;
    async function setupAiReview(testId) {
      $('ai-review').innerHTML = '';
      $('ai-review-button').dataset.test = testId;
      $('ai-review-button').disabled = false;
      $('ai-review-button').textContent = 'Review my mistakes';
      try { aiState = aiState || await api('/api/ai-consent'); } catch (error) { aiState = { available: false }; }
      $('ai-review-card').classList.toggle('hidden', !aiState.available);
    }
    async function loadAiReview(testId) {
      const button = $('ai-review-button');
      button.disabled = true;
      button.textContent = 'Reviewing…';
      try {
        const response = await fetch(`/api/mock-tests/${testId}/ai-review`, { method: 'POST', credentials: 'same-origin' });
        const data = await response.json().catch(() => ({}));
        if (response.status === 428) {
          // Pressing "Review my mistakes" is the permission; record it and ask once more.
          if (!aiState?.given) {
            await api('/api/ai-consent', { method: 'POST', body: JSON.stringify({ given: true }) });
            aiState = { ...aiState, given: true };
            return loadAiReview(testId);
          }
          throw new Error(data.detail || 'The review is unavailable right now.');
        }
        if (!response.ok) throw new Error(data.detail || 'The review is unavailable right now.');
        $('ai-review').innerHTML = `<p>${escapeHtml(data.summary)}</p>
          ${data.mistakes.length ? `<h4>Your mistakes</h4><ul class="plain">${data.mistakes.map((item) => `<li><strong>Q${escapeHtml(item.number)} · ${escapeHtml(item.concept)}</strong>: ${escapeHtml(item.why)}</li>`).join('')}</ul>` : ''}
          ${data.study_plan.length ? `<h4>7-day study plan</h4><ol>${data.study_plan.map((item) => `<li><strong>${escapeHtml(item.focus)}</strong>: ${escapeHtml(item.task)}</li>`).join('')}</ol>` : ''}
          ${data.next_step ? `<p><strong>Next:</strong> ${escapeHtml(data.next_step)}</p>` : ''}`;
        button.textContent = 'Reviewed';
      } catch (error) {
        $('ai-review').innerHTML = `<p class="muted">${escapeHtml(error.message)}</p>`;
        button.disabled = false;
        button.textContent = 'Try again';
      }
    }
    $('ai-review-button').addEventListener('click', (event) => loadAiReview(Number(event.currentTarget.dataset.test)));
    function show(view) {
      for (const id of ['setup-view', 'test-view', 'result-view']) $(id).classList.toggle('hidden', id !== view);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
    function setError(message) {
      $('setup-error').textContent = message || '';
      $('setup-error').classList.toggle('hidden', !message);
    }

    // ---------- setup ----------
    async function loadOptions() {
      const params = new URLSearchParams(window.location.search);
      try {
        state.options = await api('/api/mock-test/options');
      } catch (error) {
        setError(error.message);
        return;
      }
      const select = $('job-select');
      const jobs = state.options.jobs || [];
      const general = state.options.profile.target_roles.length ? `General practice: ${state.options.profile.target_roles.slice(0, 2).join(', ')}` : 'General practice (from your profile)';
      select.innerHTML = `<option value="">${escapeHtml(general)}</option>` + jobs.map((job, index) => {
        const label = `${job.title}${job.company ? ' · ' + job.company : ''}${job.match_score ? ' · ' + job.match_score + '% match' : ''}`;
        return `<option value="${index}">${escapeHtml(label)}</option>`;
      }).join('');
      if (!jobs.length) $('setup-status').textContent = 'Run the agent from the dashboard to get job-specific tests.';
      const wanted = params.get('job');
      if (wanted) {
        const index = jobs.findIndex((job) => job.job_id === wanted);
        if (index >= 0) select.value = String(index);
      }
      renderJobSkills();
      loadHistory();
      const testId = params.get('test');
      if (testId) openTest(Number(testId));
    }
    function selectedJob() {
      const value = $('job-select').value;
      return value === '' ? null : (state.options.jobs || [])[Number(value)];
    }
    function renderJobSkills() {
      const job = selectedJob();
      const skills = job ? job.skills : (state.options?.profile.skills || []);
      $('job-skills').innerHTML = skills.length
        ? skills.map((skill) => `<span class="chip">${escapeHtml(skill)}</span>`).join('')
        : '<span class="muted" style="font-size:13px">Topics are chosen from the job title and description.</span>';
    }
    async function loadHistory() {
      try {
        const data = await api('/api/mock-test/history');
        const tests = data.tests || [];
        $('history').innerHTML = tests.length ? `<table><thead><tr><th>Job</th><th>Score</th><th>Result</th></tr></thead><tbody>${tests.map((test) => `
          <tr><td><button type="button" data-test="${test.test_id}">${escapeHtml(test.job_title)}</button><br><span class="muted" style="font-size:12px">${escapeHtml(test.company || '')} ${escapeHtml((test.completed_at || '').slice(0, 10))}</span></td>
          <td><strong>${escapeHtml(Math.round(test.percent || 0))}%</strong><br><span class="muted" style="font-size:12px">${escapeHtml(test.score)}/${escapeHtml(test.total)}</span></td>
          <td>${escapeHtml(test.grade)}<br><span class="muted" style="font-size:12px">${escapeHtml(test.readiness)}</span></td></tr>`).join('')}</tbody></table>` : 'No completed tests yet.';
        $('history').querySelectorAll('button[data-test]').forEach((button) => button.addEventListener('click', () => openTest(Number(button.dataset.test))));
      } catch (error) {
        $('history').textContent = 'History is unavailable right now.';
      }
    }
    let quotaBlocked = false;
    function showQuota(usage) {
      if (!usage) return;
      $('quota-note').textContent = usage.message;
      quotaBlocked = !usage.unlimited && usage.remaining === 0;
      $('start-button').disabled = quotaBlocked;
    }
    async function loadQuota() {
      try {
        showQuota(((await api('/api/usage')).usage || {}).mock_test);
      } catch (error) {
        $('quota-note').textContent = '';
      }
    }
    async function startTest(setup) {
      if (!cameraReady) {
        cameraMessage('Check your camera and microphone first. Click Check Camera & Microphone above, allow access, and keep your face in view.', true);
        return;
      }
      try { await proctored.enterFullscreen(); }
      catch (error) { setError(error.message || 'Fullscreen is required.'); return; }
      setError('');
      $('start-button').disabled = true;
      $('setup-status').textContent = 'Building your test…';
      try {
        const test = await api('/api/mock-test/start', { method: 'POST', body: JSON.stringify({...setup, proctor_ready: true}) });
        state.lastSetup = setup;
        showQuota(test.usage);
        proctored.activate('mock_test', test.test_id);
        beginTest(test);
      } catch (error) {
        setError(error.message);
        if (document.fullscreenElement) await document.exitFullscreen();
        loadQuota();
      } finally {
        $('start-button').disabled = quotaBlocked;
        $('setup-status').textContent = '';
      }
    }
    async function openTest(testId) {
      try {
        const test = await api(`/api/mock-test/${encodeURIComponent(testId)}`);
        if (test.status === 'completed') renderResult(test);
        else if (test.status === 'terminated') setError('This assessment was stopped and cannot resume. Start a new test after resolving the monitoring issue.');
        else setError('An active assessment cannot resume after reloading. Start a new test with camera, microphone, and fullscreen.');
      } catch (error) {
        setError(error.message);
      }
    }

    // ---------- test runner ----------
    function beginTest(test) {
      state.test = test;
      $('test-camera-active-slot').appendChild($('test-camera-box'));
      cameraMessage('');
      state.submitting = false;
      const saved = loadProgress(test.test_id) || {};
      state.answers = saved.answers || {};
      state.marked = saved.marked || {};
      state.seconds = saved.seconds || {};
      state.current = Math.min(saved.current || 0, test.questions.length - 1);
      const remaining = typeof test.remaining_seconds === 'number' ? test.remaining_seconds : test.time_limit_seconds;
      state.deadline = Date.now() + remaining * 1000;
      $('test-title').textContent = test.job_title;
      const mix = test.difficulty_mix || {};
      const mixText = ` · ${mix.easy || 0} easy / ${mix.medium || 0} medium / ${mix.hard || 0} hard`;
      const codeText = test.coding_count ? ` · ${test.coding_count} code questions` : '';
      $('test-subtitle').textContent = `${test.company ? test.company + ' · ' : ''}${test.questions.length} questions${mixText}${codeText} · ${test.topics.slice(0, 4).join(', ')}`;
      history.replaceState(null, '', `/mock-test?test=${encodeURIComponent(test.test_id)}`);
      show('test-view');
      renderQuestion();
      clearInterval(state.timerId);
      state.timerId = setInterval(tick, 1000);
      tick();
    }
    function updateStats() {
      if (!state.test) return;
      const left = (state.deadline - Date.now()) / 1000;
      const answered = Object.values(state.answers).filter((value) => value !== null && value !== undefined).length;
      $('top-stats').innerHTML = `<span>Time left <strong class="${left < 60 ? 'low' : ''}">${formatTime(left)}</strong></span><span>Answered <strong>${answered}/${state.test.questions.length}</strong></span><span>Marked <strong>${Object.values(state.marked).filter(Boolean).length}</strong></span>`;
      return left;
    }
    function tick() {
      const left = updateStats();
      if (left !== undefined && left <= 0 && !state.submitting) submitTest(true);
    }
    function recordTime() {
      if (!state.test || !state.enteredAt) return;
      const id = state.test.questions[state.current].id;
      state.seconds[id] = (state.seconds[id] || 0) + (Date.now() - state.enteredAt) / 1000;
      state.enteredAt = Date.now();
    }
    function goTo(index) {
      recordTime();
      state.current = Math.max(0, Math.min(index, state.test.questions.length - 1));
      saveProgress();
      renderQuestion();
    }
    function renderQuestion() {
      const question = state.test.questions[state.current];
      state.enteredAt = Date.now();
      $('q-meta').innerHTML = `<span class="pill">Question ${question.number} of ${state.test.questions.length}</span><span class="pill">${escapeHtml(question.topic_label)}</span><span class="pill ${escapeHtml(question.difficulty)}">${escapeHtml(question.difficulty)}</span>${question.kind === 'code' ? '<span class="pill code">Code</span>' : ''}${question.source === 'ai_generated' ? '<span class="pill ai">AI-generated</span>' : ''}`;
      $('q-text').textContent = question.question;
      $('q-code').textContent = question.code || '';
      $('q-code').classList.toggle('hidden', !question.code);
      const chosen = state.answers[question.id];
      $('q-options').innerHTML = question.options.map((option, index) => `
        <button type="button" class="option" role="radio" aria-checked="${chosen === index}" data-index="${index}"><span class="letter">${LETTERS[index]}</span><span>${escapeHtml(option)}</span></button>`).join('');
      $('q-options').querySelectorAll('.option').forEach((button) => button.addEventListener('click', () => choose(Number(button.dataset.index))));
      $('prev-button').disabled = state.current === 0;
      $('next-button').textContent = state.current === state.test.questions.length - 1 ? 'Review & submit' : 'Next →';
      $('mark-button').textContent = state.marked[question.id] ? 'Unmark review' : 'Mark for review';
      renderPalette();
    }
    function renderPalette() {
      $('palette').innerHTML = state.test.questions.map((question, index) => {
        const classes = [
          state.answers[question.id] !== undefined && state.answers[question.id] !== null ? 'answered' : '',
          state.marked[question.id] ? 'marked' : '',
          index === state.current ? 'current' : '',
        ].filter(Boolean).join(' ');
        return `<button type="button" class="${classes}" data-index="${index}" aria-label="Question ${index + 1}">${index + 1}</button>`;
      }).join('');
      $('palette').querySelectorAll('button').forEach((button) => button.addEventListener('click', () => goTo(Number(button.dataset.index))));
      updateStats();
    }
    function choose(index) {
      const question = state.test.questions[state.current];
      state.answers[question.id] = index;
      saveProgress();
      renderQuestion();
    }
    async function submitTest(auto = false) {
      if (state.submitting || !state.test) return;
      const unanswered = state.test.questions.filter((question) => state.answers[question.id] === undefined || state.answers[question.id] === null).length;
      // In-page confirmation: a native confirm() would drop fullscreen and be
      // reported as a violation.
      if (!auto && unanswered && !(await proctored.confirm(`You have ${unanswered} unanswered question${unanswered === 1 ? '' : 's'}. Submit anyway?`, 'Submit anyway'))) return;
      if (state.submitting || !state.test) return;
      state.submitting = true;
      $('submit-error').classList.add('hidden');
      // From here the answers are final: leaving fullscreen is not a violation.
      proctored.suspend();
      recordTime();
      clearInterval(state.timerId);
      $('submit-button').disabled = true;
      $('submit-button').textContent = auto ? 'Time is up — submitting…' : 'Submitting…';
      try {
        const result = await api('/api/mock-test/submit', { method: 'POST', body: JSON.stringify({ test_id: state.test.test_id, answers: state.answers, question_seconds: state.seconds }) });
        clearProgress(state.test.test_id);
        proctored.stop();
        cameraReady = false;
        $('test-camera-slot').appendChild($('test-camera-box'));
        renderResult(result);
        loadHistory();
      } catch (error) {
        state.submitting = false;
        $('submit-button').disabled = false;
        $('submit-button').textContent = 'Submit Test';
        proctored.resume();
        $('submit-error').textContent = `Could not submit: ${error.message}. Your answers are saved; please try again.`;
        $('submit-error').classList.remove('hidden');
        state.timerId = setInterval(tick, 1000);
      }
    }

    // ---------- scorecard ----------
    function renderResult(test) {
      state.test = null;
      clearInterval(state.timerId);
      $('submit-button').disabled = false;
      $('submit-button').textContent = 'Submit Test';
      const card = test.scorecard || {};
      state.resultTestId = test.test_id;
      $('top-stats').innerHTML = `<span>Completed <strong>${escapeHtml((test.completed_at || '').slice(0, 10))}</strong></span><span>Score <strong>${escapeHtml(card.correct || 0)}/${escapeHtml(card.total || 0)}</strong></span>`;
      state.lastSetup = { job_id: test.job_id || '', run_id: test.run_id || 0, length: test.length || 'standard', difficulty: test.difficulty || 'mixed' };
      history.replaceState(null, '', `/mock-test?test=${encodeURIComponent(test.test_id)}`);
      const percent = Number(card.percent || 0);
      const ringColor = percent >= 70 ? 'var(--green)' : percent >= 50 ? 'var(--amber)' : 'var(--red)';
      $('score-ring').style.setProperty('--pct', String(percent));
      $('score-ring').style.setProperty('--ring-color', ringColor);
      $('score-percent').textContent = `${Math.round(percent)}%`;
      $('score-fraction').textContent = `${card.correct || 0}/${card.total || 0} correct`;
      $('result-title').textContent = `${card.grade || 'Scorecard'} · ${test.job_title}`;
      const improvement = card.improvement === null || card.improvement === undefined ? '' : ` · ${card.improvement >= 0 ? '+' : ''}${card.improvement} pts vs your best for this job`;
      $('result-subtitle').textContent = `${test.company ? test.company + ' · ' : ''}${(test.length || '').replace(/^./, (c) => c.toUpperCase())} test · ${test.difficulty} difficulty${improvement}`;
      const readiness = card.readiness || {};
      $('verdict').className = `verdict ${readiness.level || 'almost'}`;
      $('verdict').innerHTML = `${escapeHtml(readiness.label || '')}<small>${escapeHtml(readiness.detail || '')}</small>`;
      const time = card.time || {};
      $('stats').innerHTML = [
        ['Correct', card.correct], ['Incorrect', card.incorrect], ['Unanswered', card.unanswered],
        ['Accuracy', `${Math.round(card.accuracy || 0)}%`],
        ['Time used', `${formatTime(time.elapsed_seconds || 0)} / ${formatTime(time.limit_seconds || 0)}`],
        ...((card.coding || {}).total ? [['Code questions', `${card.coding.correct}/${card.coding.total} correct`]] : []),
      ].map(([label, value]) => `<div class="stat"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value ?? 0)}</strong></div>`).join('');
      $('topic-breakdown').innerHTML = (card.topic_breakdown || []).map((row) => `
        <div class="bar-row"><div class="bar-label"><span>${escapeHtml(row.label)}</span><span>${escapeHtml(row.correct)}/${escapeHtml(row.total)} · ${escapeHtml(Math.round(row.percent))}%</span></div>
        <div class="bar"><i class="${escapeHtml(row.status)}" style="width:${Number(row.percent) || 0}%"></i></div>
        ${row.status !== 'strong' && row.tip ? `<p class="tip">${escapeHtml(row.tip)}</p>` : ''}</div>`).join('');
      $('difficulty-breakdown').innerHTML = (card.difficulty_breakdown || []).map((row) => `
        <div class="bar-row"><div class="bar-label"><span style="text-transform:capitalize">${escapeHtml(row.difficulty)}</span><span>${escapeHtml(row.correct)}/${escapeHtml(row.total)}</span></div>
        <div class="bar"><i style="width:${Number(row.percent) || 0}%"></i></div></div>`).join('');
      $('strengths').innerHTML = (card.strengths || []).length ? card.strengths.map((item) => `<li>${escapeHtml(item)}</li>`).join('') : '<li class="muted">Score 80% or more in a topic to list it here.</li>';
      $('weak-areas').innerHTML = (card.weak_areas || []).length
        ? card.weak_areas.map((item) => `<li><strong>${escapeHtml(item.label)}</strong> (${escapeHtml(Math.round(item.percent))}%): ${escapeHtml(item.tip)}</li>`).join('')
        : '<li class="muted">No topic below 50%. Keep practising the lowest bars above.</li>';
      if (time.submitted_after_time_limit) $('weak-areas').insertAdjacentHTML('beforeend', '<li>This attempt was submitted after the time limit. Practise pacing: about one minute per question.</li>');
      setupAiReview(test.test_id);
      state.review = card.review || [];
      state.filter = 'all';
      document.querySelectorAll('#review-filters button').forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.filter === 'all')));
      renderReview();
      show('result-view');
    }
    function renderReview() {
      const items = state.review.filter((item) => state.filter === 'all' || item.status === state.filter);
      $('review-list').innerHTML = items.length ? items.map((item) => `
        <div class="review-item ${escapeHtml(item.status)}">
          <div class="q-meta"><span class="pill">Q${escapeHtml(item.number)}</span><span class="pill">${escapeHtml(item.topic_label)}</span><span class="pill ${escapeHtml(item.difficulty)}">${escapeHtml(item.difficulty)}</span>${item.source === 'ai_generated' ? '<span class="pill ai">AI-generated</span>' : ''}<span class="pill">${item.status === 'correct' ? 'Correct' : item.status === 'incorrect' ? 'Incorrect' : 'Not answered'}</span></div>
          <div class="review-q">${escapeHtml(item.question)}</div>
          ${item.code ? `<pre class="code-block">${escapeHtml(item.code)}</pre>` : ''}
          ${item.options.map((option, index) => {
            const cls = index === item.correct_index ? 'right' : index === item.selected_index ? 'wrong' : '';
            const tag = index === item.correct_index ? ' ✓ Correct answer' : index === item.selected_index ? ' ✗ Your answer' : '';
            return `<div class="review-opt ${cls}"><b>${LETTERS[index]}.</b>${escapeHtml(option)}<strong>${tag}</strong></div>`;
          }).join('')}
          ${item.explanation ? `<p class="explain">${escapeHtml(item.explanation)}</p>` : ''}
          <button type="button" class="report-q" data-question="${escapeHtml(item.id)}">Report a problem with this question</button>
        </div>`).join('') : '<p class="muted">Nothing to show for this filter.</p>';
      $('review-list').querySelectorAll('.report-q').forEach((button) => button.addEventListener('click', async () => {
        button.disabled = true;
        try {
          await api('/api/mock-test/report-question', { method: 'POST', body: JSON.stringify({ test_id: state.resultTestId, question_id: button.dataset.question, reason: 'wrong_or_unclear' }) });
          button.textContent = 'Reported - thank you. A reviewer will check this question.';
        } catch (error) {
          button.disabled = false;
          button.textContent = error.message;
        }
      }));
    }

    // ---------- events ----------
    $('job-select').addEventListener('change', renderJobSkills);
    document.querySelectorAll('#length-group button').forEach((button) => button.addEventListener('click', () => {
      state.length = button.dataset.length;
      document.querySelectorAll('#length-group button').forEach((other) => other.setAttribute('aria-pressed', String(other === button)));
    }));
    $('start-button').addEventListener('click', () => {
      const job = selectedJob();
      startTest({ job_id: job ? job.job_id : '', run_id: job ? job.run_id : 0, length: state.length, difficulty: $('difficulty-select').value });
    });
    $('test-camera-check').addEventListener('click', async () => {
      $('test-camera-check').disabled = true;
      cameraMessage('Connecting to your camera and microphone…');
      try {
        await proctored.enable();
        cameraReady = true;
        cameraMessage('');
        setError('');
      } catch (error) {
        cameraReady = false;
        cameraMessage(error.message || 'Camera and microphone check failed. Adjust your setup and try again.', true);
      } finally { $('test-camera-check').disabled = false; }
    });
    $('prev-button').addEventListener('click', () => goTo(state.current - 1));
    $('next-button').addEventListener('click', () => {
      if (state.current === state.test.questions.length - 1) submitTest(false); else goTo(state.current + 1);
    });
    $('mark-button').addEventListener('click', () => {
      const id = state.test.questions[state.current].id;
      state.marked[id] = !state.marked[id];
      saveProgress();
      renderQuestion();
    });
    $('clear-button').addEventListener('click', () => {
      delete state.answers[state.test.questions[state.current].id];
      saveProgress();
      renderQuestion();
    });
    $('submit-button').addEventListener('click', () => submitTest(false));
    $('retake-button').addEventListener('click', () => startTest(state.lastSetup || { job_id: '', run_id: 0, length: 'standard', difficulty: 'mixed' }));
    $('new-test-button').addEventListener('click', () => { history.replaceState(null, '', '/mock-test'); show('setup-view'); });
    document.querySelectorAll('#review-filters button').forEach((button) => button.addEventListener('click', () => {
      state.filter = button.dataset.filter;
      document.querySelectorAll('#review-filters button').forEach((other) => other.setAttribute('aria-pressed', String(other === button)));
      renderReview();
    }));
    document.addEventListener('keydown', (event) => {
      if (!state.test || $('test-view').classList.contains('hidden') || event.target.tagName === 'SELECT' || event.ctrlKey || event.metaKey || event.altKey) return;
      const key = event.key.toLowerCase();
      const index = ['1', '2', '3', '4'].indexOf(key) >= 0 ? ['1', '2', '3', '4'].indexOf(key) : ['a', 'b', 'c', 'd'].indexOf(key);
      if (index >= 0 && index < state.test.questions[state.current].options.length) { choose(index); event.preventDefault(); }
      else if (event.key === 'ArrowRight') { goTo(state.current + 1); event.preventDefault(); }
      else if (event.key === 'ArrowLeft') { goTo(state.current - 1); event.preventDefault(); }
      else if (key === 'm') { $('mark-button').click(); event.preventDefault(); }
    });
    window.addEventListener('beforeunload', () => { recordTime(); saveProgress(); });
    loadOptions();
    loadQuota();
  </script>
</body>
</html>
"""


def _page(user_email: str, profile: dict) -> str:
    """The signed-in dashboard. Layout and styles come from the shared app shell;
    behaviour lives in /static/ui/dashboard.js and uses only the JSON APIs."""
    from .pages import app_shell

    sources = active_job_sources()
    other_sources = [name for name in sources if name not in {"LinkedIn", "Naukri"}]
    body = """
  <section data-view="overview" aria-labelledby="overview-greeting">
    <div id="membership-slot" data-membership="notice"></div>
    <div id="workspace-note" aria-live="polite"></div>
    <div class="hero-band">
      <div class="ring" id="overview-ring" role="img" aria-label="No ATS score yet"><span>–<small>No score yet</small></span></div>
      <div>
        <h2 id="overview-greeting">Welcome</h2>
        <button class="link-button greeting-add-name hidden" id="greeting-add-name" type="button" data-name-open>Add your name</button>
        <p class="lede" id="overview-lede">Upload your resume to see your ATS score and matched jobs.</p>
        <div class="btn-row"><a class="btn btn-primary" id="overview-primary" href="#run">Upload resume</a><a class="btn hidden" id="overview-secondary" href="#jobs">View job leads</a></div>
      </div>
    </div>
    <div class="stat-strip" aria-label="Latest run">
      <div class="stat"><span class="stat-value" id="stat-jobs">–</span><span class="stat-label">Job leads in the latest run</span></div>
      <div class="stat"><span class="stat-value" id="stat-strong">–</span><span class="stat-label">Strong matches (70% and up)</span></div>
      <div class="stat"><span class="stat-value" id="stat-drafts">–</span><span class="stat-label">Drafts ready</span></div>
      <div class="stat"><span class="stat-value" id="stat-approvals">0</span><span class="stat-label">Emails waiting for approval</span></div>
    </div>
    <div class="split">
      <section class="panel" aria-labelledby="next-title"><div class="panel-head"><h3 id="next-title">Next best actions</h3></div><ul class="action-list" id="next-actions"></ul></section>
      <section class="panel" aria-labelledby="top-title"><div class="panel-head"><h3 id="top-title">Top matches</h3><a class="btn btn-sm btn-quiet" href="#jobs">All leads</a></div><div id="top-matches"></div></section>
    </div>
    <section class="panel" aria-labelledby="applied-title"><div class="panel-head"><div><h3 id="applied-title">Your applications</h3>
      <p class="muted">Jobs you applied to from your leads. Email applications are added when they are sent.</p></div></div><div id="applied-list"></div></section>
    <div class="split">
      <section class="panel" aria-labelledby="sources-title">
        <div class="panel-head"><h3 id="sources-title">Job sources</h3><span class="badge" id="source-count"><strong>__SOURCE_COUNT__</strong>&nbsp;active</span></div>
        <div class="chips" aria-label="Job sources">__SOURCE_CHIPS__</div>
      </section>
      <section class="panel" aria-labelledby="auto-title"><div class="panel-head"><h3 id="auto-title">Daily automation</h3><a class="btn btn-sm btn-quiet" href="#run">Change</a></div><div id="overview-schedule"></div></section>
    </div>
  </section>

  <section data-view="run" hidden aria-label="Run and profile">
    <div class="view-head"><div><h2>Run &amp; profile</h2><p>Run once now, or schedule a daily run. To run someone else's resume, start a new search first.</p></div>
      <div class="btn-row"><button class="btn" type="button" data-new-search>New search</button><a class="btn btn-quiet" href="/history">Run history</a></div></div>
    <div class="split-run">
      <form id="agent-form" class="panel" novalidate autocomplete="off" data-has-resume="__HAS_RESUME__">
        <p class="faint form-note" data-i18n="required-note"><span class="req">*</span> Required</p>
        <fieldset>
          <legend>Resume <span class="req" aria-hidden="true">*</span></legend>
          <label class="dropzone" for="resume">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M5 15v4a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-4"/></svg>
            <strong id="dropzone-title">Upload your resume</strong>
            <span class="faint" id="dropzone-hint">PDF, DOCX or TXT, up to 10 MB</span>
            <input id="resume" name="resume" type="file" accept=".pdf,.docx,.txt,.md" aria-describedby="saved-resume">
          </label>
          <p class="muted" id="saved-resume">__RESUME_STATUS__</p>
          <div class="fill-choice" id="fill-choice" hidden>
            <div class="fill-options" role="group" aria-label="Fill in your details">
              <button type="button" class="fill-option" id="fill-auto" aria-pressed="false"><strong>Fill from resume</strong><span>Name, contact, skills, roles, experience and profile links</span></button>
              <button type="button" class="fill-option" id="fill-manual" aria-pressed="false"><strong>I'll type them</strong><span>Keep the form as it is</span></button>
            </div>
            <p class="fill-status" id="fill-status" role="status" aria-live="polite"></p>
          </div>
        </fieldset>
        <fieldset>
          <legend>Your details</legend>
          <div class="grid-2">
            <label class="field" for="name"><span class="field-label">Full name <span class="req" aria-hidden="true">*</span></span><input id="name" name="name" autocomplete="off" required data-label="Full name" value="__NAME__"></label>
            <label class="field" for="phone"><span class="field-label">Phone <span class="req" aria-hidden="true">*</span></span><input id="phone" name="phone" type="tel" autocomplete="off" inputmode="tel" required data-label="Phone" placeholder="+91 98765 43210" value="__PHONE__"></label>
          </div>
          <label class="field" for="email"><span class="field-label">Email <span class="req" aria-hidden="true">*</span></span><input id="email" name="email" type="email" autocomplete="off" maxlength="254" required data-label="Email" value="__PROFILE_EMAIL__"></label>
          <div class="grid-2">
            <label class="field" for="linkedin_profile_url"><span class="field-label">LinkedIn profile</span> <span class="field-hint">Optional</span><input id="linkedin_profile_url" name="linkedin_profile_url" type="text" inputmode="url" autocomplete="off" placeholder="https://www.linkedin.com/in/your-name" value="__LINKEDIN_PROFILE_URL__"></label>
            <label class="field" for="naukri_profile_url"><span class="field-label">Naukri profile</span> <span class="field-hint">Optional</span><input id="naukri_profile_url" name="naukri_profile_url" type="text" inputmode="url" autocomplete="off" placeholder="https://www.naukri.com/mnjuser/profile" value="__NAUKRI_PROFILE_URL__"></label>
          </div>
        </fieldset>
        <fieldset>
          <legend>Job search</legend>
          <div class="grid-2 area-row">
            <label class="field" for="job_area"><span class="field-label">Job area</span> <span class="field-hint">Optional</span><select id="job_area" name="job_area" data-label="Job area">__JOB_AREA_OPTIONS__</select></label>
            <label class="field" for="job_area_other" id="job-area-other-field"__JOB_AREA_OTHER_HIDDEN__><span class="field-label">Your job area</span><input id="job_area_other" name="job_area_other" maxlength="60" autocomplete="off" value="__JOB_AREA_OTHER__"></label>
          </div>
          <div class="field combo-field" id="role-field">
            <label for="role-input"><span class="field-label">Target roles <span class="req" aria-hidden="true">*</span></span> <span class="field-hint">Up to 8</span></label>
            <div class="combo-picker" id="role-picker">
              <ul class="combo-chips" id="role-chips" aria-label="Selected target roles"></ul>
              <input id="role-input" type="text" role="combobox" aria-expanded="false" aria-controls="role-list" aria-autocomplete="list" autocomplete="off" spellcheck="false" maxlength="80" placeholder="Search roles, for example Data Analyst">
              <button type="button" class="combo-toggle" aria-label="Show role suggestions" tabindex="-1"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>
            </div>
            <ul class="combo-list" id="role-list" role="listbox" aria-label="Role suggestions" hidden></ul>
            <textarea id="target_roles" name="target_roles" rows="2" required data-label="Target roles" hidden>__TARGET_ROLES__</textarea>
          </div>
          <div class="field combo-field" id="location-field">
            <label for="location-input"><span class="field-label">Locations <span class="req" aria-hidden="true">*</span></span> <span class="field-hint">Cities, states, Anywhere in India, Remote or abroad</span></label>
            <div class="combo-picker" id="location-picker">
              <ul class="combo-chips" id="location-chips" aria-label="Selected locations"></ul>
              <input id="location-input" type="text" role="combobox" aria-expanded="false" aria-controls="location-list" aria-autocomplete="list" autocomplete="off" spellcheck="false" maxlength="80" placeholder="Search a city, state or country">
              <button type="button" class="combo-toggle" aria-label="Show location suggestions" tabindex="-1"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>
            </div>
            <ul class="combo-list" id="location-list" role="listbox" aria-label="Location suggestions" hidden></ul>
            <textarea id="locations" name="locations" rows="2" required data-label="Locations" hidden>__LOCATIONS__</textarea>
          </div>
          <label class="field" for="skills"><span class="field-label">Skills <span class="req" aria-hidden="true">*</span></span> <span class="field-hint">Comma separated</span><textarea id="skills" name="skills" autocomplete="off" rows="2" required data-label="Skills">__SKILLS__</textarea></label>
          <div class="grid-3">
            <label class="field" for="experience_years"><span class="field-label">Experience (years) <span class="req" aria-hidden="true">*</span></span> <span class="field-hint">0 for freshers</span><input id="experience_years" name="experience_years" autocomplete="off" type="number" min="0" max="50" step="0.5" inputmode="decimal" required data-label="Experience (years)" value="__EXPERIENCE_YEARS__"></label>
            <label class="field" for="max_jobs_per_portal"><span class="field-label">Jobs per source <span class="req" aria-hidden="true">*</span></span><input id="max_jobs_per_portal" name="max_jobs_per_portal" type="number" min="1" max="50" required data-label="Jobs per source" value="__MAX_JOBS__"></label>
            <label class="field" for="application_mode"><span class="field-label">Application mode <span class="req" aria-hidden="true">*</span></span><select id="application_mode" name="application_mode" required data-label="Application mode">__APPLICATION_OPTIONS__</select></label>
          </div>
          <label class="field" for="job_description"><span class="field-label">Job description</span> <span class="field-hint">Optional. Paste a posting to check your resume against it.</span><textarea id="job_description" name="job_description" autocomplete="off" rows="5" placeholder="Paste a job description">__JOB_DESCRIPTION__</textarea></label>
        </fieldset>
        <fieldset>
          <legend>Daily run</legend>
          <p class="form-note">Repeats this search every day at the time you choose and shows only what is new.</p>
          <label class="field field-narrow" for="daily_at"><span class="field-label">Time (IST) <span class="req" aria-hidden="true">*</span></span> <span class="field-hint">Needed only to schedule</span><input id="daily_at" name="daily_at" type="time" data-label="Daily time" value="__DAILY_AT__"></label>
          <input id="daily_timezone" name="daily_timezone" type="hidden" value="Asia/Kolkata">
        </fieldset>
        <label class="check"><input type="checkbox" id="consent" name="consent" value="true" data-label="Privacy notice consent" __CONSENT_CHECKED__> <span data-i18n="consent">I agree to the <a href="/privacy">privacy notice</a>. Recruiter emails are sent only after I approve each one.</span> <span class="req" aria-hidden="true">*</span></label>
        <div class="form-actions">
          <button class="btn btn-primary" id="run-submit" type="submit">Run agent</button>
          <button class="btn" id="schedule-run" type="button">Schedule daily run</button>
          <button class="btn btn-quiet" id="stop-scheduler" type="button">Stop daily run</button>
        </div>
      </form>
      <div class="sticky-col">
        <section class="panel hidden" id="run-progress" aria-live="polite" aria-labelledby="progress-title">
          <div class="panel-head"><h3 id="progress-title">Run progress</h3></div>
          <ol class="stages" id="run-stages"></ol>
          <p class="muted" id="run-status" style="margin-top:14px"></p>
        </section>
        <section class="panel" aria-labelledby="scheduler-title">
          <div class="panel-head"><h3 id="scheduler-title">Daily automation</h3><span class="badge" id="scheduler-pill">Off</span></div>
          <div id="scheduler-status"></div>
        </section>
      </div>
    </div>
  </section>

  <section data-view="jobs" hidden aria-label="Job leads">
    <div class="view-head"><div><h2>Job leads</h2><p>Matched by role, skills, location and experience.</p></div>
      <div class="segmented" id="layout-toggle" role="group" aria-label="Layout"><button type="button" data-layout="list" aria-pressed="true">List</button><button type="button" data-layout="table" aria-pressed="false">Table</button></div></div>
    <div class="toolbar panel" style="padding:14px 16px">
      <label class="search">Search<input id="filter-text" type="search" placeholder="Title, company, skill or location"></label>
      <label>Source<select id="filter-portal"><option value="">All sources</option></select></label>
      <label>Minimum match <span class="range-value" id="filter-score-value">0%</span><input id="filter-score" type="range" min="0" max="100" step="5" value="0"></label>
      <label>Sort<select id="filter-sort"><option value="match">Best match</option><option value="newest">Newest</option><option value="company">Company A to Z</option></select></label>
    </div>
    <div id="source-mix"></div>
    <p class="faint" id="jobs-count" aria-live="polite"></p>
    <div id="jobs-list"></div>
    <div class="btn-row" id="jobs-more" style="justify-content:center"></div>
    <div id="portal-links"></div>
  </section>

  <section data-view="jd" hidden aria-label="Job description">
    <div class="view-head"><div><h2>Prepare for a job description</h2><p>Paste the company's job description. We'll tailor your resume and prepare interview questions and a mock test for this role.</p></div></div>
    <form class="panel jd-form" id="jd-form" novalidate autocomplete="off">
      <div class="grid-2">
        <label class="field" for="jd-company"><span class="field-label">Company</span> <span class="field-hint">Optional</span><input id="jd-company" name="company" maxlength="80"></label>
        <label class="field" for="jd-title"><span class="field-label">Role</span> <span class="field-hint">Optional; read from the description if left empty</span><input id="jd-title" name="title" maxlength="80"></label>
      </div>
      <label class="field" for="jd-text"><span class="field-label">Job description</span><textarea id="jd-text" name="text" rows="8" placeholder="Paste the full job description"></textarea></label>
      <div class="jd-upload"><label class="btn btn-quiet" for="jd-file">Upload PDF or Word</label><input id="jd-file" name="file" type="file" accept=".pdf,.docx,.txt" hidden><span class="faint" id="jd-file-name"></span></div>
      <p class="fill-status warn" id="jd-error" role="alert" aria-live="polite"></p>
      <div class="btn-row"><button class="btn btn-primary" id="jd-submit" type="submit">Prepare for this job</button></div>
    </form>
    <div id="jd-list" class="jd-list" aria-live="polite"></div>
  </section>

  <section data-view="resume" hidden aria-label="Resume and ATS">
    <div class="view-head"><div><h2>Resume &amp; ATS</h2><p>Your ATS score, what to fix first, and an ATS-ready resume to download.</p></div></div>
    <div id="resume-body" style="display:grid;gap:22px"></div>
    <section class="panel" aria-labelledby="draft-title"><h3 id="draft-title" style="margin-bottom:12px">Reusable draft message</h3><div id="draft-host"></div></section>
  </section>

  <section data-view="approvals" hidden aria-label="Approvals">
    <div class="view-head"><div><h2>Emails waiting for your approval</h2><p id="approvals-summary">Review the recipient and the exact text before anything is sent.</p></div></div>
    <div id="approvals-list" style="display:grid;gap:16px" aria-live="polite"></div>
  </section>

  <dialog class="modal" id="name-dialog" aria-labelledby="name-title">
    <form method="dialog" id="name-form">
      <h2 id="name-title">Your name</h2>
      <label class="field" for="account-name"><span class="field-label">Full name</span><input id="account-name" name="account_name" autocomplete="name" maxlength="80" required></label>
      <p class="fill-status warn" id="name-error" role="alert"></p>
      <div class="btn-row" style="justify-content:flex-end;margin-top:14px"><button class="btn btn-quiet" id="name-later" value="later" type="button">Not now</button><button class="btn btn-primary" id="name-save" type="submit">Save</button></div>
    </form>
  </dialog>
  <dialog class="modal" id="missing-dialog" aria-labelledby="missing-title" aria-describedby="missing-intro">
    <h2 id="missing-title">Fill in the required details</h2>
    <p class="muted" id="missing-intro">The agent can run once these are complete:</p>
    <ul class="plain" id="missing-list"></ul>
    <div class="btn-row" style="justify-content:flex-end;margin-top:18px"><button class="btn btn-primary" id="missing-ok" type="button">Fill in now</button></div>
  </dialog>
  <dialog class="drawer" id="changes-drawer" aria-labelledby="drawer-title">
    <div class="drawer-head"><h2 id="drawer-title" style="font-size:19px">Tailored resume</h2><button class="btn btn-icon btn-quiet" id="drawer-close" type="button" aria-label="Close">×</button></div>
    <div class="drawer-body" id="drawer-body"></div>
  </dialog>
"""
    replacements = {
        "__PROFILE_EMAIL__": profile.get("email") or ("" if profile.get("is_blank") else user_email),
        "__NAME__": profile.get("name", ""),
        "__PHONE__": profile.get("phone", ""),
        "__SOURCE_COUNT__": str(len(sources)),
        "__SOURCE_CHIPS__": "".join(f'<span class="chip">{html_escape(name)}</span>' for name in sources),
        "__SOURCE_NAMES__": "Searching: " + ", ".join(sources),
        "__OTHER_SOURCE_COUNT__": str(len(other_sources)),
        "__OTHER_SOURCE_NAMES__": ", ".join(other_sources),
        "__LINKEDIN_PROFILE_URL__": profile.get("linkedin_profile_url", ""),
        "__NAUKRI_PROFILE_URL__": profile.get("naukri_profile_url", ""),
        "__TARGET_ROLES__": profile.get("target_roles", ""),
        "__LOCATIONS__": profile.get("locations", ""),
        "__SKILLS__": profile.get("skills", ""),
        "__EXPERIENCE_YEARS__": "" if profile.get("is_blank") else str(profile.get("experience_years", 0)),
        "__JOB_DESCRIPTION__": profile.get("job_description", ""),
        "__JOB_AREA_OPTIONS__": _job_area_options(profile.get("job_area", "")),
        "__JOB_AREA_OTHER__": _job_area_other(profile.get("job_area", "")),
        "__JOB_AREA_OTHER_HIDDEN__": "" if _job_area_other(profile.get("job_area", "")) else " hidden",
        "__MAX_JOBS__": str(profile.get("max_jobs_per_portal") or 20),
        "__DAILY_AT__": profile.get("daily_at", ""),
        "__HAS_RESUME__": "true" if profile.get("resume_name") else "false",
        "__RESUME_STATUS__": (
            f"Saved resume: {profile['resume_name']}. Upload a file only to replace it."
            if profile.get("resume_name")
            else "No resume saved yet."
        ),
        "__APPLICATION_OPTIONS__": (
            '<option value="draft">Draft only</option><option value="email" selected>Email recruiters after my approval</option>'
            if profile.get("application_mode") == "email"
            else '<option value="draft" selected>Draft only</option><option value="email">Email recruiters after my approval</option>'
        ),
        "__CONSENT_CHECKED__": "checked" if privacy.has_consent(user_email) else "required",
    }
    for token, value in replacements.items():
        body = body.replace(token, value if token in {"__APPLICATION_OPTIONS__", "__CONSENT_CHECKED__", "__SOURCE_CHIPS__", "__JOB_AREA_OPTIONS__", "__JOB_AREA_OTHER_HIDDEN__"} else _escape_html(value))
    actions = '<a class="btn btn-sm btn-primary" href="#run">Run agent</a>'
    return app_shell(
        "Overview", user_email, body, active="", scripts=("/static/ui/profile_form.js", "/static/ui/dashboard.js", "/static/ui/jd.js", "/static/ui/membership.js", "/static/ui/ai_tools.js"),
        is_admin=access.is_admin(user_email), actions=actions,
    )


# The institutional dashboard and the student's sharing and readiness pages.
from .campus_web import router as _campus_router  # noqa: E402  (after app exists)

app.include_router(_campus_router)
