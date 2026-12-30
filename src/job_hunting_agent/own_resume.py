"""Whose resume a run uses.

Students and teachers may run the agent only with their own resume: the name and
email on the resume must match their account. Kairoz admins can run anyone's
resume (for support and demos), and those runs are marked as not their own when
the details do not match, so they never count towards the admin's readiness.

JOB_AGENT_OWN_RESUME_ONLY=off turns the check off (used by tests with sample resumes).
"""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

from . import access, db


def enforced() -> bool:
    return os.getenv("JOB_AGENT_OWN_RESUME_ONLY", "on").strip().lower() not in {"off", "false", "0", "no"}


def account_display_name(user_email: str) -> str:
    details = access.details_for(user_email) or {}
    return str(details.get("name") or db.account_name(user_email) or "")


def _tokens(name: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    return [part for part in re.split(r"[^a-z]+", plain) if len(part) > 1]   # initials ("K.") are ignored


def same_name(first: str, second: str) -> bool:
    """'Riya Sen', 'RIYA K. SEN' and 'Sen Riya' are the same person; 'Riya Das' is not."""
    a, b = set(_tokens(first)), set(_tokens(second))
    if not a or not b:
        return False
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    return shorter <= longer


def resume_identity(resume_path: str | Path) -> tuple[str, str]:
    from .profile_extract import extract_profile

    try:
        found = extract_profile(resume_path)
    except Exception:  # an unreadable file fails the check with a clear message, not a crash
        return "", ""
    return str(found.get("name") or ""), db.normalize_email(str(found.get("email") or "")) if found.get("email") else ""


def problem(resume_path: str | Path, user_email: str, *, typed_name: str = "", typed_email: str = "") -> str:
    """Why this run is not with the account's own resume, or "" when it is."""
    account = db.normalize_email(user_email)
    name_on_resume, email_on_resume = resume_identity(resume_path)
    if not email_on_resume:
        return f"Your resume must show your email address ({account}). Add it to the resume and upload it again."
    if email_on_resume != account:
        return f"This resume belongs to {email_on_resume}. Use your own resume, with your email address {account}."
    if typed_email.strip() and db.normalize_email(typed_email) != account:
        return f"Use your own email address, {account}."
    expected = account_display_name(account)
    if expected:
        if name_on_resume and not same_name(name_on_resume, expected):
            return f"The name on this resume ({name_on_resume}) does not match your account name ({expected}). Use your own resume."
        if typed_name.strip() and not same_name(typed_name, expected):
            return f"Use your own name, {expected}, as on your account."
    return ""


def is_own(resume_path: str | Path, user_email: str, *, typed_name: str = "", typed_email: str = "") -> bool:
    return not problem(resume_path, user_email, typed_name=typed_name, typed_email=typed_email)


def check(resume_path: str | Path, user_email: str, *, typed_name: str = "", typed_email: str = "") -> None:
    """Raise ValueError for a student or teacher using someone else's resume. Admins are not stopped."""
    if not enforced() or access.is_admin(user_email):
        return
    message = problem(resume_path, user_email, typed_name=typed_name, typed_email=typed_email)
    if message:
        raise ValueError(message)
