"""Who may use the portal, and the details every user gives before using it.

Admins
    Every email on an admin domain (``JOB_AGENT_ADMIN_DOMAINS``, default
    ``kairozcorporation.com``) and every email in ``JOB_AGENT_ADMIN_EMAILS``.

Staff
    Admins plus ``JOB_AGENT_TRUSTED_EMAILS`` (extra people Kairoz lets in, who are
    not admins). Staff can always sign in and do not fill in the details form.

Listed emails (no request needed, but they fill in the details form)
    ``JOB_AGENT_PLACEMENT_EMAILS``: placement teams. After the details form their
    college is set up with them as placement cell head (or they join it if it is
    already there).
    ``JOB_AGENT_DIRECT_EMAILS``: students and teachers.

Access mode (one switch on the admin Access page, stored in the database so
every server task sees it)
    ``kairoz_only``: staff, plus anyone an admin approved: an email, a whole
    domain (for example a college's ``@college.edu.in``), an approved access
    request, or a placement-team invitation from an institution Kairoz created.
    ``open``: anyone may sign in.

Details
    Everyone except staff fills in a short form once (student or teacher) before
    using the tool. Only admins see the details (the People page).
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Any

from . import db
from .ops_db import _all, _insert, _one, _q

MODES = ("kairoz_only", "open")
ROLES = ("student", "teacher", "placement")
STUDENT_FIELDS = ("name", "mobile", "course", "batch", "specialisation", "cgpa")
TEACHER_FIELDS = ("name", "mobile", "subject", "department", "experience_years")
PLACEMENT_FIELDS = ("name", "institution")   # the email is the account itself
DETAIL_COLUMNS = ("role", "name", "mobile", "course", "batch", "specialisation", "cgpa", "subject", "department",
                  "experience_years", "institution")
_DOMAIN = re.compile(r"^(?=.{3,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_PHONE = re.compile(r"^\+?[0-9][0-9 ()-]{7,18}[0-9]$")
_CACHE_SECONDS = 20
_cache: dict[tuple[str, str], tuple[float, Any]] = {}
_cache_lock = threading.Lock()


def _csv(name: str, default: str = "") -> set[str]:
    return {item.strip().lower().lstrip("@") for item in os.getenv(name, default).split(",") if item.strip()}


def admin_domains() -> set[str]:
    return _csv("JOB_AGENT_ADMIN_DOMAINS", "kairozcorporation.com")


def _domain(email: str) -> str:
    return db.normalize_email(email).rpartition("@")[2]


def is_admin(email: str | None) -> bool:
    if not email:
        return False
    normalized = db.normalize_email(email)
    return normalized in _csv("JOB_AGENT_ADMIN_EMAILS") or _domain(normalized) in admin_domains()


def is_staff(email: str | None) -> bool:
    """Admins and trusted emails: always let in, and never asked for details."""
    return bool(email) and (is_admin(email) or db.normalize_email(email) in _csv("JOB_AGENT_TRUSTED_EMAILS"))


def placement_emails() -> set[str]:
    """Placement team emails Kairoz lets straight in (they still fill in name and institution)."""
    return _csv("JOB_AGENT_PLACEMENT_EMAILS")


def direct_emails() -> set[str]:
    """Student and teacher emails Kairoz lets straight in (they still fill in the details form)."""
    return _csv("JOB_AGENT_DIRECT_EMAILS")


def details_required() -> bool:
    return os.getenv("JOB_AGENT_REQUIRE_DETAILS", "on").strip().lower() not in {"off", "false", "0", "no"}


def _cached(kind: str, email: str, compute):
    key = (kind, db.normalize_email(email))
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < _CACHE_SECONDS:
            return hit[1]
    value = compute()
    with _cache_lock:
        if len(_cache) > 5000:
            _cache.clear()
        _cache[key] = (now, value)
    return value


def forget(email: str | None = None) -> None:
    """Drop cached answers (after an approval, a removal or a mode change)."""
    with _cache_lock:
        if email is None:
            _cache.clear()
        else:
            normalized = db.normalize_email(email)
            for key in [key for key in _cache if key[1] == normalized]:
                _cache.pop(key, None)


# ------------------------------------------------------------------ settings
def init_access_db() -> None:
    pk = "SERIAL PRIMARY KEY" if db.IS_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"
    real = "DOUBLE PRECISION" if db.IS_POSTGRES else "REAL"
    statements = [
        f"""CREATE TABLE IF NOT EXISTS app_settings (
              key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_by TEXT NOT NULL DEFAULT '', updated_at {real} NOT NULL)""",
        # Approved emails and domains (kind = 'email' or 'domain').
        f"""CREATE TABLE IF NOT EXISTS access_grants (
              id {pk}, kind TEXT NOT NULL, value TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
              created_by TEXT NOT NULL DEFAULT '', created_at {real} NOT NULL, UNIQUE (kind, value))""",
        # People who asked for access while the portal is locked.
        f"""CREATE TABLE IF NOT EXISTS access_requests (
              id {pk}, user_email TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', role TEXT NOT NULL DEFAULT '',
              mobile TEXT NOT NULL DEFAULT '', organisation TEXT NOT NULL DEFAULT '', message TEXT NOT NULL DEFAULT '',
              status TEXT NOT NULL DEFAULT 'pending', decided_by TEXT NOT NULL DEFAULT '', decided_at {real},
              created_at {real} NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_access_requests_status ON access_requests(status, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_access_requests_email ON access_requests(user_email)",
        # Every step of every request, never edited: requested, updated, approved, rejected, access_removed.
        f"""CREATE TABLE IF NOT EXISTS access_request_events (
              id {pk}, request_id INTEGER NOT NULL, user_email TEXT NOT NULL, action TEXT NOT NULL,
              from_status TEXT NOT NULL DEFAULT '', to_status TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL DEFAULT '',
              note TEXT NOT NULL DEFAULT '', created_at {real} NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_access_request_events_request ON access_request_events(request_id, created_at)",
        # The details form (one row per user).
        f"""CREATE TABLE IF NOT EXISTS user_details (
              user_email TEXT PRIMARY KEY, role TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', mobile TEXT NOT NULL DEFAULT '',
              course TEXT NOT NULL DEFAULT '', batch TEXT NOT NULL DEFAULT '', specialisation TEXT NOT NULL DEFAULT '',
              cgpa TEXT NOT NULL DEFAULT '', subject TEXT NOT NULL DEFAULT '', department TEXT NOT NULL DEFAULT '',
              experience_years TEXT NOT NULL DEFAULT '', created_at {real} NOT NULL, updated_at {real} NOT NULL)""",
    ]
    with db.connection() as conn:
        if db.IS_POSTGRES:
            conn.execute("SELECT pg_advisory_xact_lock(4815162344)")
        for statement in statements:
            conn.execute(statement)
        db._ensure_column(conn, "user_details", "institution", "TEXT NOT NULL DEFAULT ''")
        db._ensure_column(conn, "access_requests", "decision_note", "TEXT NOT NULL DEFAULT ''")
        db._ensure_column(conn, "access_requests", "updated_at", real)
        # Requests made before the history table existed get their first steps written once.
        _q(conn, """INSERT INTO access_request_events (request_id, user_email, action, to_status, actor, created_at)
                    SELECT r.id, r.user_email, 'requested', 'pending', r.user_email, r.created_at FROM access_requests r
                    WHERE NOT EXISTS (SELECT 1 FROM access_request_events e WHERE e.request_id = r.id)""")
        _q(conn, """INSERT INTO access_request_events (request_id, user_email, action, from_status, to_status, actor, created_at)
                    SELECT r.id, r.user_email, r.status, 'pending', r.status, r.decided_by, r.decided_at FROM access_requests r
                    WHERE r.status IN ('approved', 'rejected') AND r.decided_at IS NOT NULL
                    AND NOT EXISTS (SELECT 1 FROM access_request_events e WHERE e.request_id = r.id AND e.action = r.status)""")


def access_mode() -> str:
    def compute() -> str:
        with db.connection() as conn:
            row = _one(conn, "SELECT value FROM app_settings WHERE key = 'access_mode'")
        value = (row or {}).get("value") or os.getenv("JOB_AGENT_ACCESS_DEFAULT", "kairoz_only").strip().lower()
        return value if value in MODES else "kairoz_only"
    return _cached("mode", "_", compute)


def mode_details() -> dict[str, Any]:
    with db.connection() as conn:
        row = _one(conn, "SELECT value, updated_by, updated_at FROM app_settings WHERE key = 'access_mode'") or {}
    return {"mode": access_mode(), "updated_by": row.get("updated_by") or "", "updated_at": row.get("updated_at")}


def set_access_mode(mode: str, by: str) -> str:
    if mode not in MODES:
        raise ValueError("Unknown access mode.")
    now = time.time()
    with db.connection() as conn:
        if _one(conn, "SELECT key FROM app_settings WHERE key = 'access_mode'"):
            _q(conn, "UPDATE app_settings SET value = ?, updated_by = ?, updated_at = ? WHERE key = 'access_mode'", (mode, db.normalize_email(by), now))
        else:
            _q(conn, "INSERT INTO app_settings (key, value, updated_by, updated_at) VALUES ('access_mode', ?, ?, ?)", (mode, db.normalize_email(by), now))
    forget()
    return mode


# ------------------------------------------------------------------ who may sign in
def access_reason(email: str) -> str:
    """Why this email may sign in ("" = it may not)."""
    normalized = db.normalize_email(email)
    if is_admin(normalized):
        return "admin"
    if is_staff(normalized):
        return "trusted"

    def compute() -> str:
        with db.connection() as conn:
            # Someone an admin took access away from stays out, in both modes, until an admin allows them again.
            if _one(conn, "SELECT id FROM access_grants WHERE kind = 'block' AND value = ?", (normalized,)):
                return ""
            if normalized in placement_emails():
                return "placement_listed"
            if normalized in direct_emails():
                return "listed"
            if access_mode() == "open":
                return "open"
            if _one(conn, "SELECT id FROM access_grants WHERE kind = 'email' AND value = ?", (normalized,)):
                return "email"
            if _one(conn, "SELECT id FROM access_grants WHERE kind = 'domain' AND value = ?", (_domain(normalized),)):
                return "domain"
            # Placement teams and students of an institution Kairoz created.
            member = _one(conn, "SELECT role FROM institution_members WHERE user_email = ? AND status IN ('invited', 'active') "
                                "ORDER BY role LIMIT 1", (normalized,))
            # Anyone who already used the portal keeps access; only new emails have to ask.
            existing = _one(conn, "SELECT id FROM users WHERE email = ?", (normalized,))
        if member:
            return "placement_team" if member.get("role") == "admin" else "invitation"
        return "existing" if existing else ""
    return _cached("access", normalized, compute)


def may_sign_in(email: str) -> bool:
    return bool(access_reason(email))


# ------------------------------------------------------------------ approved emails and domains
def normalize_domain(value: str) -> str:
    domain = str(value or "").strip().lower().lstrip("@").removeprefix("www.")
    if "@" in domain or not _DOMAIN.match(domain):
        raise ValueError("Enter a domain like college.edu.in.")
    if domain in {"gmail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com", "live.com", "icloud.com", "rediffmail.com", "proton.me", "protonmail.com"}:
        raise ValueError("A public email domain would let anyone in. Approve single emails instead.")
    return domain


def grant(kind: str, value: str, by: str, note: str = "") -> dict[str, Any]:
    if kind not in {"email", "domain"}:
        raise ValueError("Choose email or domain.")
    value = db.normalize_email(value) if kind == "email" else normalize_domain(value)
    with db.connection() as conn:
        if kind == "email":
            _q(conn, "DELETE FROM access_grants WHERE kind = 'block' AND value = ?", (value,))
        existing = _one(conn, "SELECT * FROM access_grants WHERE kind = ? AND value = ?", (kind, value))
        if not existing:
            _insert(conn, "INSERT INTO access_grants (kind, value, note, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
                    (kind, value, note[:200], db.normalize_email(by), time.time()))
            existing = _one(conn, "SELECT * FROM access_grants WHERE kind = ? AND value = ?", (kind, value))
    forget()
    return existing or {}


def revoke(grant_id: int, by: str = "") -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM access_grants WHERE id = ?", (int(grant_id),))
        if row:
            _q(conn, "DELETE FROM access_grants WHERE id = ?", (int(grant_id),))
            if row["kind"] == "email":   # keep the Approved list true: their request moves to Rejected
                for request in _all(conn, "SELECT * FROM access_requests WHERE user_email = ? AND status = 'approved'", (row["value"],)):
                    _set_status(conn, request, "rejected", by, "Removed from approved emails", action="access_removed")
                _block(conn, row["value"], by, "Removed from approved emails")
    forget()
    return row


def _block(conn, email: str, by: str, note: str) -> None:
    """Keep someone out even though they already have an account."""
    if not _one(conn, "SELECT id FROM access_grants WHERE kind = 'block' AND value = ?", (email,)):
        _insert(conn, "INSERT INTO access_grants (kind, value, note, created_by, created_at) VALUES ('block', ?, ?, ?, ?)",
                (email, note[:200], db.normalize_email(by) if by else "", time.time()))


def block(email: str, by: str, note: str = "") -> None:
    normalized = db.normalize_email(email)
    with db.connection() as conn:
        _q(conn, "DELETE FROM access_grants WHERE kind = 'email' AND value = ?", (normalized,))
        _block(conn, normalized, by, note)
    forget(normalized)


def allow_again(block_id: int) -> dict[str, Any] | None:
    """Lift a removal: the person can sign in again (as someone who already has an account)."""
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM access_grants WHERE id = ? AND kind = 'block'", (int(block_id),))
        if row:
            _q(conn, "DELETE FROM access_grants WHERE id = ?", (int(block_id),))
    forget()
    return row


def allow_email(email: str) -> bool:
    normalized = db.normalize_email(email)
    with db.connection() as conn:
        row = _one(conn, "SELECT id FROM access_grants WHERE kind = 'block' AND value = ?", (normalized,))
        if row:
            _q(conn, "DELETE FROM access_grants WHERE id = ?", (row["id"],))
    forget(normalized)
    return bool(row)


def existing_accounts() -> int:
    with db.connection() as conn:
        row = _one(conn, "SELECT COUNT(*) AS n FROM users u WHERE NOT EXISTS "
                         "(SELECT 1 FROM access_grants g WHERE g.kind = 'block' AND g.value = u.email)")
    return int((row or {}).get("n") or 0)


def grants() -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT * FROM access_grants ORDER BY kind, value")


# ------------------------------------------------------------------ access requests
REQUEST_STATUSES = ("pending", "approved", "rejected")


def _event(conn, request: dict[str, Any], action: str, actor: str, *, from_status: str = "", to_status: str = "", note: str = "") -> None:
    _insert(conn, """INSERT INTO access_request_events (request_id, user_email, action, from_status, to_status, actor, note, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (int(request["id"]), request["user_email"], action, from_status, to_status, db.normalize_email(actor) if "@" in str(actor) else str(actor or ""),
             str(note or "")[:300], time.time()))


def _set_status(conn, request: dict[str, Any], status: str, by: str, note: str = "", *, action: str = "") -> bool:
    """Move one request to a new list; the WHERE on the old status stops two admins deciding the same request at once."""
    now = time.time()
    changed = _q(
        conn, "UPDATE access_requests SET status = ?, decided_by = ?, decided_at = ?, decision_note = ?, updated_at = ? WHERE id = ? AND status = ?",
        (status, db.normalize_email(by) if by else "", now, str(note or "")[:300], now, int(request["id"]), request["status"]),
    ).rowcount
    if changed:
        _event(conn, request, action or status, by, from_status=request["status"], to_status=status, note=note)
    return bool(changed)


def create_request(email: str, *, name: str, role: str, mobile: str, organisation: str, message: str) -> dict[str, Any]:
    normalized = db.normalize_email(email)
    if role not in ROLES:
        raise ValueError("Choose student, teacher or placement staff.")
    name = " ".join(str(name).split())[:80]
    organisation = " ".join(str(organisation).split())[:120]
    if not name:
        raise ValueError("Enter your full name.")
    if not organisation:
        raise ValueError("Enter your institution name." if role == "placement" else "Enter your college or organisation.")
    mobile = "" if role == "placement" else valid_mobile(mobile)   # placement staff give name and institution only
    message = str(message or "").strip()[:500]
    now = time.time()
    with db.connection() as conn:
        pending = _one(conn, "SELECT * FROM access_requests WHERE user_email = ? AND status = 'pending'", (normalized,))
        if pending:   # asked again while waiting: same request, details refreshed, first request time kept
            _q(conn, "UPDATE access_requests SET name = ?, role = ?, mobile = ?, organisation = ?, message = ?, updated_at = ? WHERE id = ?",
               (name, role, mobile, organisation, message, now, pending["id"]))
            _event(conn, pending, "updated", normalized, from_status="pending", to_status="pending")
            return {**pending, "updated": True}
        # A new request (also after an earlier rejection: the old one stays in Rejected as a record).
        request_id = _insert(conn, """INSERT INTO access_requests (user_email, name, role, mobile, organisation, message, created_at, updated_at)
                                      VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                             (normalized, name, role, mobile, organisation, message, now, now))
        row = _one(conn, "SELECT * FROM access_requests WHERE id = ?", (request_id,)) or {}
        _event(conn, row, "requested", normalized, to_status="pending")
        return row


def request_counts() -> dict[str, int]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT status, COUNT(*) AS n FROM access_requests GROUP BY status")
    counts = {status: 0 for status in REQUEST_STATUSES}
    counts.update({row["status"]: int(row["n"]) for row in rows if row["status"] in counts})
    return counts


def requests(status: str = "pending", query: str = "", limit: int = 500) -> list[dict[str, Any]]:
    clauses, params = [], []
    if status in REQUEST_STATUSES:
        clauses.append("status = ?")
        params.append(status)
    if query.strip():
        like = f"%{query.strip().lower()[:80]}%"
        clauses.append("(LOWER(user_email) LIKE ? OR LOWER(name) LIKE ? OR LOWER(organisation) LIKE ?)")
        params += [like, like, like]
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    # Pending: oldest first, so nobody waits forever. Decided lists: latest decision first.
    order = "created_at ASC" if status == "pending" else "COALESCE(decided_at, created_at) DESC"
    with db.connection() as conn:
        return _all(conn, f"SELECT * FROM access_requests {where} ORDER BY {order} LIMIT ?", (*params, int(limit)))


def request_history(request_id: int) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT action, from_status, to_status, actor, note, created_at FROM access_request_events "
                          "WHERE request_id = ? ORDER BY created_at, id", (int(request_id),))


def decide_request(request_id: int, *, approve: bool, by: str, note: str = "") -> dict[str, Any] | None:
    """Approve or reject. Works from any list, so an admin can change their mind:
    pending -> approved / rejected, rejected -> approved, approved -> rejected (removes their access).
    Returns None when the request is missing or already in that list."""
    target = "approved" if approve else "rejected"
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM access_requests WHERE id = ?", (int(request_id),))
        if not row or row["status"] == target or not _set_status(conn, row, target, by, note):
            return None
        if not approve:
            _q(conn, "DELETE FROM access_grants WHERE kind = 'email' AND value = ?", (row["user_email"],))
            if row["status"] == "approved":   # taking access away from someone who may already have an account
                _block(conn, row["user_email"], by, note or "Moved to rejected")
    if approve:
        grant("email", row["user_email"], by, note=f"Access request #{row['id']}")
    forget(row["user_email"])
    return {**row, "status": target, "previous_status": row["status"]}


def latest_request(email: str) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT * FROM access_requests WHERE user_email = ? ORDER BY created_at DESC LIMIT 1", (db.normalize_email(email),))


# ------------------------------------------------------------------ details form
def valid_mobile(value: str) -> str:
    mobile = " ".join(str(value or "").split())
    digits = re.sub(r"\D", "", mobile)
    if not _PHONE.match(mobile) or not 10 <= len(digits) <= 15:
        raise ValueError("Enter a mobile number with 10 digits (with +91 or your country code if you like).")
    return mobile


def clean_details(role: str, payload: dict[str, Any]) -> dict[str, str]:
    """Validate the details form; raise ValueError with a message for the first problem."""
    if role not in ROLES:
        raise ValueError("Choose student, teacher or placement staff.")

    def text(key: str, label: str, limit: int = 120, required: bool = True) -> str:
        value = " ".join(str(payload.get(key) or "").split())[:limit]
        if required and not value:
            raise ValueError(f"Enter your {label}.")
        return value

    out = {"role": role, "name": text("name", "full name", 80)}
    if role == "placement":
        out["institution"] = text("institution", "institution name")
        return out
    out["mobile"] = valid_mobile(payload.get("mobile") or "")
    if role == "student":
        out.update(course=text("course", "course"), batch=text("batch", "batch", 40),
                   specialisation=text("specialisation", "specialisation"))
        cgpa = str(payload.get("cgpa") or "").strip()
        if cgpa:
            try:
                number = float(cgpa)
            except ValueError as exc:
                raise ValueError("Enter CGPA as a number, for example 8.2.") from exc
            if not 0 <= number <= 10:
                raise ValueError("Enter CGPA on a 10-point scale (0 to 10).")
            cgpa = f"{number:g}"
        out["cgpa"] = cgpa
    else:
        out.update(subject=text("subject", "speciality or subject"), department=text("department", "department"))
        experience = str(payload.get("experience_years") or "").strip()
        try:
            years = float(experience)
        except ValueError as exc:
            raise ValueError("Enter your experience in years, for example 5.") from exc
        if not 0 <= years <= 60:
            raise ValueError("Enter your experience in years (0 to 60).")
        out["experience_years"] = f"{years:g}"
    return out


def save_details(email: str, details: dict[str, str]) -> dict[str, Any]:
    normalized = db.normalize_email(email)
    columns = DETAIL_COLUMNS
    values = tuple(str(details.get(column) or "") for column in columns)
    now = time.time()
    with db.connection() as conn:
        if _one(conn, "SELECT user_email FROM user_details WHERE user_email = ?", (normalized,)):
            _q(conn, f"UPDATE user_details SET {', '.join(f'{c} = ?' for c in columns)}, updated_at = ? WHERE user_email = ?",
               (*values, now, normalized))
        else:
            _q(conn, f"INSERT INTO user_details (user_email, {', '.join(columns)}, created_at, updated_at) "
                     f"VALUES (?, {', '.join('?' for _ in columns)}, ?, ?)", (normalized, *values, now, now))
    forget(normalized)
    return details_for(normalized) or {}


def details_for(email: str) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT * FROM user_details WHERE user_email = ?", (db.normalize_email(email),))


def needs_details(email: str | None) -> bool:
    """Whether this signed-in user must fill in the details form before using the tool."""
    if not email or not details_required() or is_staff(email):
        return False
    return _cached("details", email, lambda: details_for(email) is None)


def people(role: str = "", query: str = "", limit: int = 2000) -> list[dict[str, Any]]:
    """Every account with its details, for the admin People page."""
    with db.connection() as conn:
        users = _all(conn, "SELECT email, display_name, created_at, last_login_at FROM users ORDER BY id DESC LIMIT ?", (int(limit),))
        details = {row["user_email"]: row for row in _all(conn, "SELECT * FROM user_details")}
        institutions = {row["user_email"]: row for row in _all(conn, """
            SELECT m.user_email, m.role AS member_role, m.status AS member_status, i.name AS institution
            FROM institution_members m JOIN institutions i ON i.id = m.institution_id
            WHERE m.status IN ('invited', 'active')""")}
    rows = []
    needle = query.strip().casefold()
    for user in users:
        email = user["email"]
        item = details.get(email) or {}
        member = institutions.get(email) or {}
        row = {
            "email": email, "name": item.get("name") or user.get("display_name") or "",
            "role": item.get("role") or ("staff" if is_staff(email) else ""),
            "details_filled": bool(item), "mobile": item.get("mobile") or "",
            "course": item.get("course") or "", "batch": item.get("batch") or "", "specialisation": item.get("specialisation") or "",
            "cgpa": item.get("cgpa") or "", "subject": item.get("subject") or "", "department": item.get("department") or "",
            "experience_years": item.get("experience_years") or "",
            "institution": item.get("institution") or member.get("institution") or "", "access": access_reason(email) or "blocked",
            "created_at": str(user.get("created_at") or ""), "last_login_at": str(user.get("last_login_at") or ""),
        }
        if role and row["role"] != role:
            continue
        if needle and needle not in " ".join(str(value) for value in row.values()).casefold():
            continue
        rows.append(row)
    return rows
