"""Storage for student preparation: job descriptions, career outcomes and
starting (baseline) scores.

Tables are created in ops_db.init_ops_db and removed with the rest of a
user's data by ops_db.delete_user_rows. Every read and write is scoped to the
signed-in user's email.
"""

from __future__ import annotations

import time
from typing import Any

from . import db
from .ops_db import J, _all, _insert, _json, _one, _q

MAX_DESCRIPTIONS = 30
OUTCOME_KINDS = ("application", "interview", "offer", "placed")
OUTCOME_STATUSES = ("unconfirmed", "confirmed")
BASELINE_METRICS = ("resume_score", "mock_test", "mock_interview")


# ------------------------------------------------------------- job descriptions
def save_job_description(user_email: str, *, company: str, title: str, description: str, file_name: str,
                         analysis: dict[str, Any]) -> int:
    now = time.time()
    with db.connection() as conn:
        return _insert(
            conn,
            "INSERT INTO job_descriptions (user_email, company, title, description, file_name, analysis, resume, ts, updated) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (db.normalize_email(user_email), company, title, description, file_name, J(analysis), J({}), now, now),
        )


def _decode(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    row["analysis"] = _json(row.get("analysis"), {})
    row["resume"] = _json(row.get("resume"), {})
    return row


def job_description(user_email: str, item_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM job_descriptions WHERE id = ? AND user_email = ?", (int(item_id), db.normalize_email(user_email)))
    return _decode(row)


def job_descriptions(user_email: str, limit: int = MAX_DESCRIPTIONS) -> list[dict[str, Any]]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT * FROM job_descriptions WHERE user_email = ? ORDER BY ts DESC, id DESC LIMIT ?",
                    (db.normalize_email(user_email), int(limit)))
    return [item for item in (_decode(row) for row in rows) if item]


def update_job_description_resume(user_email: str, item_id: int, resume: dict[str, Any]) -> None:
    with db.connection() as conn:
        _q(conn, "UPDATE job_descriptions SET resume = ?, updated = ? WHERE id = ? AND user_email = ?",
           (J(resume), time.time(), int(item_id), db.normalize_email(user_email)))


def delete_job_description(user_email: str, item_id: int) -> bool:
    with db.connection() as conn:
        cursor = _q(conn, "DELETE FROM job_descriptions WHERE id = ? AND user_email = ?", (int(item_id), db.normalize_email(user_email)))
        return bool(cursor.rowcount)


def count_job_descriptions(user_email: str) -> int:
    with db.connection() as conn:
        row = _one(conn, "SELECT COUNT(*) AS n FROM job_descriptions WHERE user_email = ?", (db.normalize_email(user_email),))
    return int((row or {}).get("n") or 0)


# ------------------------------------------------------------- outcomes
def add_outcome(user_email: str, *, kind: str, company: str, role: str, happened_on: str, note: str,
                entered_by: str = "student", status: str = "unconfirmed", confirmed_by: str = "") -> int:
    if kind not in OUTCOME_KINDS:
        raise ValueError("Unknown outcome.")
    if status not in OUTCOME_STATUSES:
        raise ValueError("Unknown status.")
    with db.connection() as conn:
        return _insert(
            conn,
            "INSERT INTO career_outcomes (user_email, kind, company, role, status, entered_by, happened_on, note, ts, confirmed_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (db.normalize_email(user_email), kind, company, role, status, entered_by, happened_on, note, time.time(), confirmed_by),
        )


def outcomes(user_email: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT id, kind, company, role, status, entered_by, confirmed_by, happened_on, note, ts FROM career_outcomes "
                          "WHERE user_email = ? ORDER BY ts DESC, id DESC", (db.normalize_email(user_email),))


def set_outcome_status(user_email: str, item_id: int, status: str, confirmed_by: str) -> bool:
    """The placement team confirms (or un-confirms) one of a student's entries."""
    if status not in OUTCOME_STATUSES:
        raise ValueError("Unknown status.")
    with db.connection() as conn:
        cursor = _q(conn, "UPDATE career_outcomes SET status = ?, confirmed_by = ? WHERE id = ? AND user_email = ?",
                    (status, confirmed_by if status == "confirmed" else "", int(item_id), db.normalize_email(user_email)))
        return bool(cursor.rowcount)


def delete_outcome(user_email: str, item_id: int) -> bool:
    with db.connection() as conn:
        # A confirmed entry is the placement team's record; the student can no longer remove it.
        cursor = _q(conn, "DELETE FROM career_outcomes WHERE id = ? AND user_email = ? AND entered_by = 'student' AND status = 'unconfirmed'",
                    (int(item_id), db.normalize_email(user_email)))
        return bool(cursor.rowcount)


# ------------------------------------------------------------- starting scores
def record_baseline(user_email: str, metric: str, value: float, source: str = "", *, ts: float | None = None) -> bool:
    """Keep the first score of each kind. Later scores never overwrite it."""
    if metric not in BASELINE_METRICS or not user_email:
        return False
    normalized = db.normalize_email(user_email)
    with db.connection() as conn:
        if _one(conn, "SELECT id FROM baseline_scores WHERE user_email = ? AND metric = ?", (normalized, metric)):
            return False
        # ON CONFLICT: two requests storing the first score at once keep one row.
        cursor = _q(conn, "INSERT INTO baseline_scores (user_email, metric, value, source, ts) VALUES (?, ?, ?, ?, ?) "
                          "ON CONFLICT (user_email, metric) DO NOTHING",
                    (normalized, metric, float(value), source, float(ts if ts is not None else time.time())))
        return bool(cursor.rowcount)


def baselines(user_email: str) -> dict[str, dict[str, Any]]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT metric, value, source, ts FROM baseline_scores WHERE user_email = ?", (db.normalize_email(user_email),))
    return {row["metric"]: {"value": float(row["value"]), "source": row["source"], "ts": float(row["ts"])} for row in rows}


# ------------------------------------------------------------- applications from job leads
APPLIED_VIA = ("email", "portal")


def record_application(user_email: str, *, job_id: str, company: str, role: str, job_url: str, via: str) -> dict[str, Any]:
    """One application per job. An email sent for a job, or the student pressing "I've applied", records it.
    It is a normal outcome, so Progress, the placement report and the coach count it."""
    email = db.normalize_email(user_email)
    job_id = str(job_id or "")[:300]
    with db.connection() as conn:
        existing = _one(conn, "SELECT id, applied_via, ts FROM career_outcomes WHERE user_email = ? AND kind = 'application' AND job_id = ?",
                        (email, job_id)) if job_id else None
        if existing:
            return {"id": existing["id"], "created": False}
        new_id = _insert(conn, "INSERT INTO career_outcomes (user_email, kind, company, role, status, entered_by, happened_on, note, ts, "
                               "confirmed_by, job_id, job_url, applied_via) VALUES (?, 'application', ?, ?, 'unconfirmed', 'student', ?, '', ?, '', ?, ?, ?)",
                         (email, company[:80], role[:80], time.strftime("%Y-%m-%d"), time.time(), job_id, job_url[:500],
                          via if via in APPLIED_VIA else "portal"))
    return {"id": new_id, "created": True}


def applications(user_email: str, limit: int = 200) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT id, company, role, status, happened_on, job_id, job_url, applied_via, ts FROM career_outcomes "
                          "WHERE user_email = ? AND kind = 'application' ORDER BY ts DESC LIMIT ?", (db.normalize_email(user_email), int(limit)))


def remove_application(user_email: str, job_id: str) -> bool:
    """Undo "I've applied" (only the student's own, unconfirmed, portal entries)."""
    with db.connection() as conn:
        cursor = _q(conn, "DELETE FROM career_outcomes WHERE user_email = ? AND kind = 'application' AND job_id = ? AND job_id <> '' "
                          "AND entered_by = 'student' AND status = 'unconfirmed' AND applied_via = 'portal'",
                    (db.normalize_email(user_email), str(job_id)[:300]))
        return bool(cursor.rowcount)
