"""Storage for placement teams (institutions), their students and shared job descriptions.

Kairoz creates an institution and names its first admins. Admins invite
students by email; a student's data becomes visible to the institution only
after the student accepts, and stops when they leave. Every read here is
scoped to one institution id, which callers check the admin belongs to.
Tables are created in ops_db.init_ops_db; a deleted account's member,
copy and reminder rows go with the rest of its data (ops_db.USER_TABLES).
"""

from __future__ import annotations

import time
from typing import Any

from . import db
from .ops_db import J, _all, _insert, _json, _one, _q

ROLES = ("admin", "student")
STATUSES = ("invited", "active", "declined", "left")
MAX_INVITES_PER_LIST = 500
MAX_SHARED_JDS = 200

# What a placement team sees for a student who accepted. Shown to the student before they accept.
SHARED_WITH_INSTITUTION = (
    "Your name, email, batch, course and specialisation",
    "Profile and resume completion (not the resume file)",
    "Resume score: first and latest",
    "Mock test and mock interview scores over time (not your answers)",
    "Skills to improve, and how well you match the job descriptions they share",
    "Applications, interview calls, offers and placements you record",
    "When you were last active",
)
NOT_SHARED = (
    "Your resume file and its text",
    "Your mock test and interview answers or recordings",
    "Your job leads, drafts and recruiter emails",
)


def _norm(email: str) -> str:
    return db.normalize_email(email)


def _clean(value: Any, limit: int = 80) -> str:
    return " ".join(str(value or "").split())[:limit]


# ------------------------------------------------------------- institutions
def create_institution(name: str, created_by: str, admin_emails: list[str]) -> int:
    now = time.time()
    with db.connection() as conn:
        institution_id = _insert(conn, "INSERT INTO institutions (name, created_by, created_at) VALUES (?, ?, ?)",
                                 (_clean(name, 120), _norm(created_by), now))
    add_admins(institution_id, admin_emails, created_by)
    return institution_id


def institution(institution_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT id, name, created_by, created_at FROM institutions WHERE id = ?", (int(institution_id),))


def institutions() -> list[dict[str, Any]]:
    """Every institution with member counts (for Kairoz admins)."""
    with db.connection() as conn:
        rows = _all(conn, "SELECT id, name, created_by, created_at FROM institutions ORDER BY name")
        counts = _all(conn, "SELECT institution_id, role, status, COUNT(*) AS n FROM institution_members GROUP BY institution_id, role, status")
        admins = _all(conn, "SELECT institution_id, user_email FROM institution_members WHERE role = 'admin' AND status = 'active' ORDER BY user_email")
    for row in rows:
        row["admins"] = [item["user_email"] for item in admins if item["institution_id"] == row["id"]]
        row["students"] = {status: sum(int(item["n"]) for item in counts if item["institution_id"] == row["id"]
                                       and item["role"] == "student" and item["status"] == status) for status in STATUSES}
    return rows


def rename_institution(institution_id: int, name: str) -> None:
    with db.connection() as conn:
        _q(conn, "UPDATE institutions SET name = ? WHERE id = ?", (_clean(name, 120), int(institution_id)))


def add_admins(institution_id: int, emails: list[str], invited_by: str) -> int:
    """Admins are named by Kairoz, so they are active straight away."""
    added = 0
    now = time.time()
    with db.connection() as conn:
        for email in emails:
            normalized = _norm(email)
            existing = _one(conn, "SELECT id FROM institution_members WHERE institution_id = ? AND user_email = ?",
                            (int(institution_id), normalized))
            if existing:
                _q(conn, "UPDATE institution_members SET role = 'admin', status = 'active', joined_at = ? WHERE id = ?", (now, existing["id"]))
            else:
                _insert(conn, "INSERT INTO institution_members (institution_id, user_email, role, status, invited_by, invited_at, joined_at) "
                              "VALUES (?, ?, 'admin', 'active', ?, ?, ?)", (int(institution_id), normalized, _norm(invited_by), now, now))
            added += 1
    return added


def remove_member(institution_id: int, email: str) -> bool:
    with db.connection() as conn:
        cursor = _q(conn, "DELETE FROM institution_members WHERE institution_id = ? AND user_email = ?", (int(institution_id), _norm(email)))
        return bool(cursor.rowcount)


def admin_institutions(email: str) -> list[dict[str, Any]]:
    """Institutions this person manages."""
    if not email:
        return []
    with db.connection() as conn:
        return _all(conn, "SELECT i.id, i.name FROM institutions i JOIN institution_members m ON m.institution_id = i.id "
                          "WHERE m.user_email = ? AND m.role = 'admin' AND m.status = 'active' ORDER BY i.name", (_norm(email),))


def is_admin(email: str, institution_id: int) -> bool:
    """Placement cell head or staff: may change data. Deans and programme directors use the dashboard's own checks."""
    with db.connection() as conn:
        return bool(_one(conn, "SELECT id FROM institution_members WHERE institution_id = ? AND user_email = ? AND role = 'admin' AND status = 'active' "
                               "AND staff_role IN ('', 'head', 'staff')", (int(institution_id), _norm(email))))


# ------------------------------------------------------------- students
def invite_students(institution_id: int, rows: list[dict[str, str]], invited_by: str) -> dict[str, Any]:
    """Add or update invited students. A student who already accepted keeps their status; only batch details change."""
    result: dict[str, Any] = {"invited": [], "updated": [], "skipped": []}
    now = time.time()
    with db.connection() as conn:
        for row in rows[:MAX_INVITES_PER_LIST]:
            email = _norm(row["email"])
            details = (_clean(row.get("batch"), 40), _clean(row.get("course"), 60), _clean(row.get("specialisation"), 60))
            existing = _one(conn, "SELECT id, role, status FROM institution_members WHERE institution_id = ? AND user_email = ?",
                            (int(institution_id), email))
            if existing and existing["role"] == "admin":
                result["skipped"].append({"email": email, "reason": "Already an admin of this institution."})
            elif existing:
                if existing["status"] == "active":
                    _q(conn, "UPDATE institution_members SET batch = ?, course = ?, specialisation = ? WHERE id = ?",
                       (*details, existing["id"]))
                else:  # invited again, or re-invited after declining or leaving
                    _q(conn, "UPDATE institution_members SET batch = ?, course = ?, specialisation = ?, status = 'invited', invited_at = ? WHERE id = ?",
                       (*details, now, existing["id"]))
                result["updated" if existing["status"] in {"active", "invited"} else "invited"].append(email)
            else:
                _insert(conn, "INSERT INTO institution_members (institution_id, user_email, role, batch, course, specialisation, status, invited_by, invited_at) "
                              "VALUES (?, ?, 'student', ?, ?, ?, 'invited', ?, ?)", (int(institution_id), email, *details, _norm(invited_by), now))
                result["invited"].append(email)
    return result


def update_student(institution_id: int, email: str, *, batch: str, course: str, specialisation: str) -> bool:
    with db.connection() as conn:
        cursor = _q(conn, "UPDATE institution_members SET batch = ?, course = ?, specialisation = ? "
                          "WHERE institution_id = ? AND user_email = ? AND role = 'student'",
                    (_clean(batch, 40), _clean(course, 60), _clean(specialisation, 60), int(institution_id), _norm(email)))
        return bool(cursor.rowcount)


def students(institution_id: int, *, status: str | None = None) -> list[dict[str, Any]]:
    sql = ("SELECT m.user_email, m.batch, m.course, m.specialisation, m.status, m.invited_at, m.joined_at, u.display_name, u.last_login_at "
           "FROM institution_members m LEFT JOIN users u ON u.email = m.user_email WHERE m.institution_id = ? AND m.role = 'student'")
    params: tuple[Any, ...] = (int(institution_id),)
    if status:
        sql += " AND m.status = ?"
        params += (status,)
    with db.connection() as conn:
        return _all(conn, sql + " ORDER BY m.batch, m.user_email", params)


def student(institution_id: int, email: str, *, active_only: bool = True) -> dict[str, Any] | None:
    sql = "SELECT * FROM institution_members WHERE institution_id = ? AND user_email = ? AND role = 'student'"
    if active_only:
        sql += " AND status = 'active'"
    with db.connection() as conn:
        return _one(conn, sql, (int(institution_id), _norm(email)))


def memberships(email: str) -> list[dict[str, Any]]:
    """A student's invitations and memberships, newest first."""
    with db.connection() as conn:
        return _all(conn, "SELECT m.institution_id, i.name, m.status, m.batch, m.course, m.specialisation, m.invited_at, m.joined_at "
                          "FROM institution_members m JOIN institutions i ON i.id = m.institution_id "
                          "WHERE m.user_email = ? AND m.role = 'student' ORDER BY m.invited_at DESC", (_norm(email),))


def respond(email: str, institution_id: int, accept: bool) -> dict[str, Any]:
    normalized = _norm(email)
    with db.connection() as conn:
        row = _one(conn, "SELECT id, status FROM institution_members WHERE institution_id = ? AND user_email = ? AND role = 'student'",
                   (int(institution_id), normalized))
        if not row or row["status"] not in {"invited", "declined"}:
            raise LookupError("No invitation from this institution.")
        if accept:
            other = _one(conn, "SELECT institution_id FROM institution_members WHERE user_email = ? AND role = 'student' AND status = 'active' "
                               "AND institution_id <> ?", (normalized, int(institution_id)))
            if other:
                raise ValueError("You already share your progress with another institution. Stop sharing there first.")
            _q(conn, "UPDATE institution_members SET status = 'active', joined_at = ?, consent_version = 1, withdrawn_at = NULL WHERE id = ?",
               (time.time(), row["id"]))
        else:
            _q(conn, "UPDATE institution_members SET status = 'declined', declined_at = ? WHERE id = ?", (time.time(), row["id"]))
    from .campus_db import record_consent

    record_consent(institution_id, normalized, "given" if accept else "declined", 1 if accept else 0)
    return {"status": "active" if accept else "declined"}


def leave(email: str, institution_id: int) -> bool:
    from .campus_db import withdraw

    return withdraw(email, institution_id)


def batches(institution_id: int) -> dict[str, list[str]]:
    rows = students(institution_id)
    values = lambda key: sorted({row[key] for row in rows if row.get(key)})  # noqa: E731
    return {"batch": values("batch"), "course": values("course"), "specialisation": values("specialisation")}


# ------------------------------------------------------------- shared job descriptions
def save_shared_jd(institution_id: int, *, company: str, title: str, description: str, file_name: str,
                   batches_: list[str], created_by: str) -> int:
    with db.connection() as conn:
        return _insert(conn, "INSERT INTO institution_jds (institution_id, company, title, description, file_name, batches, created_by, ts) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (int(institution_id), company, title, description, file_name, J(batches_), _norm(created_by), time.time()))


def _decode_jd(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row:
        row["batches"] = _json(row.get("batches"), [])
    return row


def shared_jds(institution_id: int) -> list[dict[str, Any]]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT * FROM institution_jds WHERE institution_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
                    (int(institution_id), MAX_SHARED_JDS))
    return [item for item in (_decode_jd(row) for row in rows) if item]


def shared_jd(institution_id: int, jd_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _decode_jd(_one(conn, "SELECT * FROM institution_jds WHERE institution_id = ? AND id = ?", (int(institution_id), int(jd_id))))


def delete_shared_jd(institution_id: int, jd_id: int) -> bool:
    """Stops sharing. Copies already in students' lists stay theirs."""
    with db.connection() as conn:
        cursor = _q(conn, "DELETE FROM institution_jds WHERE institution_id = ? AND id = ?", (int(institution_id), int(jd_id)))
        _q(conn, "DELETE FROM institution_jd_copies WHERE institution_id = ? AND institution_jd_id = ?", (int(institution_id), int(jd_id)))
        return bool(cursor.rowcount)


def record_copy(institution_id: int, jd_id: int, email: str, job_description_id: int) -> None:
    with db.connection() as conn:
        _q(conn, "INSERT INTO institution_jd_copies (institution_jd_id, institution_id, user_email, job_description_id, ts) "
                 "VALUES (?, ?, ?, ?, ?) ON CONFLICT (institution_jd_id, user_email) DO NOTHING",
           (int(jd_id), int(institution_id), _norm(email), int(job_description_id), time.time()))


def copies(institution_id: int) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT institution_jd_id, user_email, job_description_id FROM institution_jd_copies WHERE institution_id = ?",
                    (int(institution_id),))


def shared_jd_ids_for(email: str) -> dict[int, int]:
    """job_description_id -> institution id, for marking shared entries in the student's list."""
    with db.connection() as conn:
        rows = _all(conn, "SELECT job_description_id, institution_id FROM institution_jd_copies WHERE user_email = ?", (_norm(email),))
    return {int(row["job_description_id"]): int(row["institution_id"]) for row in rows}


# ------------------------------------------------------------- reminders
def add_reminder(institution_id: int, email: str, message: str, sent_by: str, emailed: bool) -> None:
    with db.connection() as conn:
        _insert(conn, "INSERT INTO institution_reminders (institution_id, user_email, message, sent_by, emailed, ts) VALUES (?, ?, ?, ?, ?, ?)",
                (int(institution_id), _norm(email), message[:500], _norm(sent_by), int(bool(emailed)), time.time()))


def last_reminders(institution_id: int) -> dict[str, float]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT user_email, MAX(ts) AS ts FROM institution_reminders WHERE institution_id = ? GROUP BY user_email",
                    (int(institution_id),))
    return {row["user_email"]: float(row["ts"]) for row in rows}


def latest_reminder_for(email: str, since: float) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT r.message, r.ts, i.name FROM institution_reminders r JOIN institutions i ON i.id = r.institution_id "
                          "WHERE r.user_email = ? AND r.ts >= ? ORDER BY r.ts DESC LIMIT 1", (_norm(email), float(since)))


# ------------------------------------------------------------- activity (one query per kind for the whole list)
def _in_clause(emails: list[str]) -> str:
    return ",".join("?" for _ in emails)


def activity(emails: list[str]) -> dict[str, dict[str, Any]]:
    """Per student: counts and the latest time of runs, completed mock tests and completed interviews."""
    result: dict[str, dict[str, Any]] = {email: {"runs": 0, "tests": 0, "interviews": 0, "times": []} for email in emails}
    with db.connection() as conn:
        for start in range(0, len(emails), 400):  # stay under SQLite's bound-parameter limit
            chunk = emails[start:start + 400]
            _activity_chunk(conn, chunk, result)
    return result


def _activity_chunk(conn: Any, emails: list[str], result: dict[str, dict[str, Any]]) -> None:
    marks = _in_clause(emails)
    queries = (
        ("runs", f"SELECT user_email, COUNT(*) AS n, MAX(created_at) AS t FROM run_records WHERE user_email IN ({marks}) GROUP BY user_email"),
        ("tests", f"SELECT user_email, COUNT(*) AS n, MAX(completed_at) AS t FROM mock_test_records WHERE status = 'completed' AND user_email IN ({marks}) GROUP BY user_email"),
        ("interviews", f"SELECT user_email, COUNT(*) AS n, MAX(completed_at) AS t FROM mock_interview_records WHERE status = 'completed' AND user_email IN ({marks}) GROUP BY user_email"),
    )
    for key, sql in queries:
        for row in _all(conn, sql, tuple(emails)):
            bucket = result.get(row["user_email"])
            if bucket is not None:
                bucket[key] = int(row["n"] or 0)
                bucket["times"].append(row["t"])


def practice_for_jobs(job_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Completed mock tests per job id ("jd:jd-12"), for company readiness."""
    if not job_ids:
        return {}
    with db.connection() as conn:
        rows = _all(conn, f"SELECT job_id, user_email, MAX(score_percent) AS best FROM mock_test_records WHERE status = 'completed' "
                          f"AND job_id IN ({_in_clause(job_ids)}) GROUP BY job_id, user_email", tuple(job_ids))
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        out.setdefault(row["job_id"], {})[row["user_email"]] = float(row["best"] or 0)
    return out


# ------------------------------------------------------------- account requests
REQUEST_STATUSES = ("pending", "approved", "rejected")
# Personal mailboxes: shown to Kairoz as a warning, since a college's own domain is easier to trust.
PERSONAL_DOMAINS = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com", "live.com",
                    "rediffmail.com", "icloud.com", "proton.me", "protonmail.com", "aol.com", "zoho.com", "ymail.com"}


def personal_email(email: str) -> bool:
    return _norm(email).rsplit("@", 1)[-1] in PERSONAL_DOMAINS


def save_request(email: str, details: dict[str, Any]) -> int:
    with db.connection() as conn:
        return _insert(conn, "INSERT INTO institution_requests (user_email, institution_name, contact_name, role, phone, city, website, "
                             "students, extra_admins, message, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
                       (_norm(email), details["institution_name"], details["contact_name"], details["role"], details["phone"],
                        details["city"], details["website"], details["students"], J(details["extra_admins"]), details["message"], time.time()))


def _decode_request(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row:
        row["extra_admins"] = _json(row.get("extra_admins"), [])
        row["personal_email"] = personal_email(row["user_email"])
    return row


def requests_for(email: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT * FROM institution_requests WHERE user_email = ? ORDER BY created_at DESC, id DESC LIMIT 10", (_norm(email),))
    return [item for item in (_decode_request(row) for row in rows) if item]


def account_requests(status: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    sql, params = "SELECT * FROM institution_requests", ()
    if status:
        sql, params = sql + " WHERE status = ?", (status,)
    with db.connection() as conn:
        rows = _all(conn, sql + " ORDER BY created_at DESC, id DESC LIMIT ?", (*params, int(limit)))
    return [item for item in (_decode_request(row) for row in rows) if item]


def account_request(request_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _decode_request(_one(conn, "SELECT * FROM institution_requests WHERE id = ?", (int(request_id),)))


def decide_request(request_id: int, *, approve: bool, decided_by: str, note: str, institution_id: int | None = None) -> bool:
    """Only a pending request can be decided, so two admins clicking at once cannot create two institutions."""
    with db.connection() as conn:
        cursor = _q(conn, "UPDATE institution_requests SET status = ?, decided_by = ?, decision_note = ?, institution_id = ?, decided_at = ? "
                          "WHERE id = ? AND status = 'pending'",
                    ("approved" if approve else "rejected", _norm(decided_by), note[:300], institution_id, time.time(), int(request_id)))
        return bool(cursor.rowcount)


def claim_request(request_id: int, decided_by: str) -> bool:
    """Mark a pending request as being approved; returns False if someone else decided it first."""
    with db.connection() as conn:
        cursor = _q(conn, "UPDATE institution_requests SET status = 'approving', decided_by = ? WHERE id = ? AND status = 'pending'",
                    (_norm(decided_by), int(request_id)))
        return bool(cursor.rowcount)


def finish_approval(request_id: int, institution_id: int, note: str) -> None:
    with db.connection() as conn:
        _q(conn, "UPDATE institution_requests SET status = 'approved', institution_id = ?, decision_note = ?, decided_at = ? WHERE id = ?",
           (int(institution_id), note[:300], time.time(), int(request_id)))


def release_request(request_id: int) -> None:
    with db.connection() as conn:
        _q(conn, "UPDATE institution_requests SET status = 'pending', decided_by = '' WHERE id = ? AND status = 'approving'", (int(request_id),))
