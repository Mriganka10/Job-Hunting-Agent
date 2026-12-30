"""Storage for the institutional dashboard (Version 1).

Extends the placement-team tables (institutions, institution_members,
institution_jds) and adds what they lack: programmes, batches, consent history,
score settings, nightly readiness scores, job matches, follow-ups, notes,
offers, final outcomes, yearly totals and the access log.

Nothing here writes to a student's tests, interviews or resumes; those are only
read (readiness.py). A deleted account's rows go with the rest of its data
(ops_db.USER_TABLES); yearly totals hold no names and stay.
"""

from __future__ import annotations

import time
from typing import Any

from . import db
from .ops_db import J, _all, _insert, _json, _one, _q

STAFF_ROLES = ("head", "staff", "dean", "director")
STAFF_ROLE_NAMES = {"head": "Placement cell head", "staff": "Placement staff", "dean": "Dean", "director": "Programme director"}
CAREER_PLANS = ("job", "higher_studies", "own_venture")
CAREER_PLAN_NAMES = {"job": "Job", "higher_studies": "Higher studies", "own_venture": "Own venture"}
OUTCOMES = ("placed", "higher_studies", "own_venture", "still_looking", "opted_out")
OUTCOME_NAMES = {"placed": "Placed", "higher_studies": "Higher studies", "own_venture": "Own venture",
                 "still_looking": "Still looking", "opted_out": "Opted out"}
FOLLOW_UP_STATUSES = ("open", "in_progress", "closed")
CONSENT_VERSION = 2          # 1 = the first wording (scores only), 2 = adds the resume
CONSENT_WORDING = ("I agree that Job Hunting Agent may share my resume, academic details, test and interview scores, readiness "
                   "level and placement status with my institution's placement cell, Dean and programme director, so that they "
                   "can support my career preparation and placement. I can withdraw this at any time from Privacy & my data.")
ACADEMIC_FIELDS = ("roll_no", "programme_id", "batch_id", "cgpa", "cgpa_scale", "marks_10", "marks_12", "marks_graduation",
                   "backlogs", "work_months", "career_plan")


def _norm(email: str) -> str:
    return db.normalize_email(email)


def clean(value: Any, limit: int = 80) -> str:
    return " ".join(str(value or "").split())[:limit]


def init_campus_db() -> None:
    pk = "SERIAL PRIMARY KEY" if db.IS_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"
    real = "DOUBLE PRECISION" if db.IS_POSTGRES else "REAL"
    jtype = "JSONB" if db.IS_POSTGRES else "TEXT"
    statements = [
        f"""CREATE TABLE IF NOT EXISTS institution_programmes (
              id {pk}, institution_id INTEGER NOT NULL, name TEXT NOT NULL, specialisation TEXT NOT NULL DEFAULT '',
              active INTEGER NOT NULL DEFAULT 1, created_at {real} NOT NULL, UNIQUE (institution_id, name, specialisation))""",
        f"""CREATE TABLE IF NOT EXISTS institution_batches (
              id {pk}, institution_id INTEGER NOT NULL, programme_id INTEGER NOT NULL DEFAULT 0, start_year INTEGER NOT NULL,
              end_year INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at {real} NOT NULL,
              UNIQUE (institution_id, programme_id, start_year, end_year))""",
        f"""CREATE TABLE IF NOT EXISTS institution_consents (
              id {pk}, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL, action TEXT NOT NULL,
              wording_version INTEGER NOT NULL DEFAULT 0, wording TEXT NOT NULL DEFAULT '', at {real} NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_institution_consents ON institution_consents(institution_id, user_email, at)",
        f"""CREATE TABLE IF NOT EXISTS institution_score_settings (
              id {pk}, institution_id INTEGER NOT NULL, version INTEGER NOT NULL, weights {jtype}, cutoffs {jtype},
              active_from {real} NOT NULL, created_by TEXT NOT NULL DEFAULT '', UNIQUE (institution_id, version))""",
        f"""CREATE TABLE IF NOT EXISTS institution_readiness (
              id {pk}, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL, score_date TEXT NOT NULL,
              resume {real}, tests {real}, interviews {real}, consistency {real}, total INTEGER, level TEXT NOT NULL,
              settings_version INTEGER NOT NULL DEFAULT 0, computed_at {real} NOT NULL,
              UNIQUE (institution_id, user_email, score_date))""",
        "CREATE INDEX IF NOT EXISTS idx_institution_readiness_day ON institution_readiness(institution_id, score_date)",
        f"""CREATE TABLE IF NOT EXISTS institution_job_matches (
              id {pk}, institution_jd_id INTEGER NOT NULL, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL,
              eligible INTEGER NOT NULL DEFAULT 0, reason TEXT NOT NULL DEFAULT '', match_percent INTEGER,
              computed_at {real} NOT NULL, shortlisted_by TEXT NOT NULL DEFAULT '', shortlisted_at {real},
              UNIQUE (institution_jd_id, user_email))""",
        f"""CREATE TABLE IF NOT EXISTS institution_follow_ups (
              id {pk}, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL, reasons {jtype}, origin TEXT NOT NULL DEFAULT 'auto',
              assigned_to TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open', due_on TEXT NOT NULL DEFAULT '',
              created_by TEXT NOT NULL DEFAULT '', created_at {real} NOT NULL, updated_at {real} NOT NULL,
              closed_at {real}, closed_by TEXT NOT NULL DEFAULT '')""",
        "CREATE INDEX IF NOT EXISTS idx_institution_follow_ups ON institution_follow_ups(institution_id, status)",
        f"""CREATE TABLE IF NOT EXISTS institution_notes (
              id {pk}, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL, follow_up_id INTEGER NOT NULL DEFAULT 0,
              author TEXT NOT NULL, note TEXT NOT NULL, at {real} NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_institution_notes ON institution_notes(institution_id, user_email, at)",
        f"""CREATE TABLE IF NOT EXISTS institution_offers (
              id {pk}, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL, company TEXT NOT NULL, role TEXT NOT NULL DEFAULT '',
              offered_on TEXT NOT NULL DEFAULT '', fixed_pay {real}, variable_pay {real}, accepted INTEGER NOT NULL DEFAULT 0,
              joining_on TEXT NOT NULL DEFAULT '', proof_uri TEXT NOT NULL DEFAULT '', proof_name TEXT NOT NULL DEFAULT '',
              entered_by TEXT NOT NULL DEFAULT 'student', created_by TEXT NOT NULL DEFAULT '', created_at {real} NOT NULL,
              status TEXT NOT NULL DEFAULT 'unconfirmed', confirmed_by TEXT NOT NULL DEFAULT '', confirmed_at {real})""",
        "CREATE INDEX IF NOT EXISTS idx_institution_offers ON institution_offers(institution_id, user_email)",
        f"""CREATE TABLE IF NOT EXISTS institution_final_outcomes (
              id {pk}, institution_id INTEGER NOT NULL, user_email TEXT NOT NULL, batch_id INTEGER NOT NULL DEFAULT 0,
              outcome TEXT NOT NULL, offer_id INTEGER NOT NULL DEFAULT 0, entered_by TEXT NOT NULL DEFAULT '',
              confirmed_by TEXT NOT NULL DEFAULT '', confirmed_at {real}, updated_at {real} NOT NULL,
              UNIQUE (institution_id, user_email))""",
        f"""CREATE TABLE IF NOT EXISTS institution_yearly_totals (
              id {pk}, institution_id INTEGER NOT NULL, programme_id INTEGER NOT NULL DEFAULT 0, year INTEGER NOT NULL,
              graduating INTEGER NOT NULL DEFAULT 0, placed INTEGER NOT NULL DEFAULT 0, higher_studies INTEGER NOT NULL DEFAULT 0,
              median_fixed {real}, median_total {real}, source TEXT NOT NULL DEFAULT 'season', saved_by TEXT NOT NULL DEFAULT '',
              saved_at {real} NOT NULL, UNIQUE (institution_id, programme_id, year))""",
        f"""CREATE TABLE IF NOT EXISTS institution_access_log (
              id {pk}, institution_id INTEGER NOT NULL, staff_email TEXT NOT NULL, user_email TEXT NOT NULL DEFAULT '',
              action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', at {real} NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_institution_access_log ON institution_access_log(institution_id, at)",
    ]
    with db.connection() as conn:
        if db.IS_POSTGRES:
            conn.execute("SELECT pg_advisory_xact_lock(4815162345)")
        for statement in statements:
            conn.execute(statement)
        for column, definition in (("city", "TEXT NOT NULL DEFAULT ''"), ("status", "TEXT NOT NULL DEFAULT 'active'"),
                                   ("salary_basis", "TEXT NOT NULL DEFAULT 'total'")):
            db._ensure_column(conn, "institutions", column, definition)
        for column, definition in (
            ("staff_role", "TEXT NOT NULL DEFAULT ''"), ("programme_id", "INTEGER NOT NULL DEFAULT 0"),
            ("batch_id", "INTEGER NOT NULL DEFAULT 0"), ("roll_no", "TEXT NOT NULL DEFAULT ''"), ("cgpa", real),
            ("cgpa_scale", real), ("marks_10", real), ("marks_12", real), ("marks_graduation", real), ("backlogs", "INTEGER"),
            ("work_months", "INTEGER"), ("career_plan", "TEXT NOT NULL DEFAULT ''"), ("academics_updated_at", real),
            ("verified_by", "TEXT NOT NULL DEFAULT ''"), ("verified_at", real), ("consent_version", "INTEGER NOT NULL DEFAULT 0"),
            ("declined_at", real), ("withdrawn_at", real),
        ):
            db._ensure_column(conn, "institution_members", column, definition)
        for column, definition in (("min_cgpa", real), ("max_backlogs", "INTEGER"), ("programme_ids", jtype), ("batch_ids", jtype),
                                   ("skills", jtype), ("closes_on", "TEXT NOT NULL DEFAULT ''"), ("status", "TEXT NOT NULL DEFAULT 'open'")):
            db._ensure_column(conn, "institution_jds", column, definition)
        # A roll number is used once per college, so a student cannot appear twice.
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_institution_members_roll ON institution_members(institution_id, roll_no) "
                     "WHERE roll_no <> ''")
        # Existing placement-team members keep full rights: they become heads.
        _q(conn, "UPDATE institution_members SET staff_role = 'head' WHERE role = 'admin' AND staff_role = ''")
        # Students who accepted before consent versions existed agreed to the first wording (scores, no resume).
        _q(conn, "UPDATE institution_members SET consent_version = 1 WHERE role = 'student' AND status = 'active' AND consent_version = 0")


# ------------------------------------------------------------------ staff
def staff_member(institution_id: int, email: str) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT * FROM institution_members WHERE institution_id = ? AND user_email = ? AND role = 'admin' AND status = 'active'",
                    (int(institution_id), _norm(email)))


def staff_institutions(email: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT i.id, i.name, m.staff_role, m.programme_id FROM institutions i JOIN institution_members m "
                          "ON m.institution_id = i.id WHERE m.user_email = ? AND m.role = 'admin' AND m.status = 'active' ORDER BY i.name",
                    (_norm(email),))


def staff(institution_id: int) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT m.id, m.user_email, m.staff_role, m.programme_id, m.status, m.joined_at, u.display_name, u.last_login_at "
                          "FROM institution_members m LEFT JOIN users u ON u.email = m.user_email "
                          "WHERE m.institution_id = ? AND m.role = 'admin' ORDER BY m.status, m.staff_role, m.user_email", (int(institution_id),))


def set_staff(institution_id: int, email: str, role: str, programme_id: int, by: str) -> None:
    now = time.time()
    normalized = _norm(email)
    with db.connection() as conn:
        row = _one(conn, "SELECT id, role FROM institution_members WHERE institution_id = ? AND user_email = ?", (int(institution_id), normalized))
        if row and row["role"] == "student":
            raise ValueError("This email belongs to a student of this college.")
        if row:
            _q(conn, "UPDATE institution_members SET staff_role = ?, programme_id = ?, status = 'active', joined_at = COALESCE(joined_at, ?) WHERE id = ?",
               (role, int(programme_id), now, row["id"]))
        else:
            _insert(conn, "INSERT INTO institution_members (institution_id, user_email, role, staff_role, programme_id, status, invited_by, "
                          "invited_at, joined_at) VALUES (?, ?, 'admin', ?, ?, 'active', ?, ?, ?)",
                    (int(institution_id), normalized, role, int(programme_id), _norm(by), now, now))


def switch_off_staff(institution_id: int, member_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM institution_members WHERE id = ? AND institution_id = ? AND role = 'admin'", (int(member_id), int(institution_id)))
        if row:
            _q(conn, "UPDATE institution_members SET status = 'left' WHERE id = ?", (row["id"],))
    return row


def active_heads(institution_id: int) -> int:
    with db.connection() as conn:
        row = _one(conn, "SELECT COUNT(*) AS n FROM institution_members WHERE institution_id = ? AND role = 'admin' AND status = 'active' "
                         "AND staff_role = 'head'", (int(institution_id),))
    return int((row or {}).get("n") or 0)


# ------------------------------------------------------------------ programmes and batches
def programmes(institution_id: int, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT * FROM institution_programmes WHERE institution_id = ?" + ("" if include_inactive else " AND active = 1")
    with db.connection() as conn:
        return _all(conn, sql + " ORDER BY name, specialisation", (int(institution_id),))


def programme_label(row: dict[str, Any] | None) -> str:
    if not row:
        return ""
    return f"{row['name']} {row['specialisation']}".strip() if row.get("specialisation") else str(row["name"])


def add_programme(institution_id: int, name: str, specialisation: str) -> int:
    name, specialisation = clean(name, 60), clean(specialisation, 60)
    if not name:
        raise ValueError("Enter the programme name.")
    with db.connection() as conn:
        existing = _one(conn, "SELECT id FROM institution_programmes WHERE institution_id = ? AND LOWER(name) = LOWER(?) AND LOWER(specialisation) = LOWER(?)",
                        (int(institution_id), name, specialisation))
        if existing:
            _q(conn, "UPDATE institution_programmes SET active = 1 WHERE id = ?", (existing["id"],))
            return int(existing["id"])
        return _insert(conn, "INSERT INTO institution_programmes (institution_id, name, specialisation, created_at) VALUES (?, ?, ?, ?)",
                       (int(institution_id), name, specialisation, time.time()))


def set_programme_active(institution_id: int, programme_id: int, active: bool) -> bool:
    with db.connection() as conn:
        return bool(_q(conn, "UPDATE institution_programmes SET active = ? WHERE id = ? AND institution_id = ?",
                       (1 if active else 0, int(programme_id), int(institution_id))).rowcount)


def batches(institution_id: int, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT * FROM institution_batches WHERE institution_id = ?" + ("" if include_inactive else " AND active = 1")
    with db.connection() as conn:
        return _all(conn, sql + " ORDER BY start_year DESC, end_year DESC", (int(institution_id),))


def batch_label(row: dict[str, Any] | None) -> str:
    return f"{row['start_year']}–{row['end_year']}" if row else ""


def add_batch(institution_id: int, start_year: int, end_year: int, programme_id: int = 0) -> int:
    if not (2000 <= int(start_year) <= 2100 and int(start_year) < int(end_year) <= int(start_year) + 6):
        raise ValueError("Enter a batch like 2025 to 2027 (end year after start year, at most 6 years).")
    with db.connection() as conn:
        existing = _one(conn, "SELECT id FROM institution_batches WHERE institution_id = ? AND programme_id = ? AND start_year = ? AND end_year = ?",
                        (int(institution_id), int(programme_id), int(start_year), int(end_year)))
        if existing:
            _q(conn, "UPDATE institution_batches SET active = 1 WHERE id = ?", (existing["id"],))
            return int(existing["id"])
        return _insert(conn, "INSERT INTO institution_batches (institution_id, programme_id, start_year, end_year, created_at) VALUES (?, ?, ?, ?, ?)",
                       (int(institution_id), int(programme_id), int(start_year), int(end_year), time.time()))


def set_batch_active(institution_id: int, batch_id: int, active: bool) -> bool:
    with db.connection() as conn:
        return bool(_q(conn, "UPDATE institution_batches SET active = ? WHERE id = ? AND institution_id = ?",
                       (1 if active else 0, int(batch_id), int(institution_id))).rowcount)


# ------------------------------------------------------------------ students (members with role student)
MEMBER_COLUMNS = ("m.id, m.institution_id, m.user_email, m.status, m.invited_at, m.joined_at, m.batch, m.course, m.specialisation, "
                  "m.programme_id, m.batch_id, m.roll_no, m.cgpa, m.cgpa_scale, m.marks_10, m.marks_12, m.marks_graduation, "
                  "m.backlogs, m.work_months, m.career_plan, m.academics_updated_at, m.verified_by, m.verified_at, "
                  "m.consent_version, m.declined_at, m.withdrawn_at, u.display_name, u.created_at AS registered_at, u.last_login_at")


def members(institution_id: int) -> list[dict[str, Any]]:
    """Every student row of a college, with account data when they registered."""
    with db.connection() as conn:
        return _all(conn, f"SELECT {MEMBER_COLUMNS} FROM institution_members m LEFT JOIN users u ON u.email = m.user_email "
                          "WHERE m.institution_id = ? AND m.role = 'student' ORDER BY m.user_email", (int(institution_id),))


def member(institution_id: int, member_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, f"SELECT {MEMBER_COLUMNS} FROM institution_members m LEFT JOIN users u ON u.email = m.user_email "
                          "WHERE m.institution_id = ? AND m.id = ? AND m.role = 'student'", (int(institution_id), int(member_id)))


def member_by_email(institution_id: int, email: str) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, f"SELECT {MEMBER_COLUMNS} FROM institution_members m LEFT JOIN users u ON u.email = m.user_email "
                          "WHERE m.institution_id = ? AND m.user_email = ? AND m.role = 'student'", (int(institution_id), _norm(email)))


def student_membership(email: str) -> dict[str, Any] | None:
    """The college a student shares with, or the newest invitation."""
    with db.connection() as conn:
        rows = _all(conn, f"SELECT {MEMBER_COLUMNS}, i.name AS institution_name FROM institution_members m "
                          "JOIN institutions i ON i.id = m.institution_id LEFT JOIN users u ON u.email = m.user_email "
                          "WHERE m.user_email = ? AND m.role = 'student' ORDER BY m.invited_at DESC", (_norm(email),))
    active = [row for row in rows if row["status"] == "active"]
    waiting = [row for row in rows if row["status"] in {"invited", "declined"}]
    return (active or waiting or rows or [None])[0]


def save_academics(institution_id: int, member_id: int, values: dict[str, Any], *, by: str, verified: bool) -> None:
    """Students' edits clear the college's confirmation; the college's own edits are confirmed."""
    sets = ", ".join(f"{field} = ?" for field in values)
    now = time.time()
    extra = (", verified_by = ?, verified_at = ?", (_norm(by), now)) if verified else (", verified_by = '', verified_at = NULL", ())
    with db.connection() as conn:
        _q(conn, f"UPDATE institution_members SET {sets}, academics_updated_at = ?{extra[0]} WHERE id = ? AND institution_id = ?",
           (*values.values(), now, *extra[1], int(member_id), int(institution_id)))


def verify(institution_id: int, member_id: int, by: str) -> bool:
    with db.connection() as conn:
        return bool(_q(conn, "UPDATE institution_members SET verified_by = ?, verified_at = ? WHERE id = ? AND institution_id = ? AND role = 'student'",
                       (_norm(by), time.time(), int(member_id), int(institution_id))).rowcount)


def roll_taken(institution_id: int, roll_no: str, except_member: int = 0) -> bool:
    with db.connection() as conn:
        return bool(_one(conn, "SELECT id FROM institution_members WHERE institution_id = ? AND LOWER(roll_no) = LOWER(?) AND id <> ?",
                         (int(institution_id), roll_no, int(except_member))))


def import_students(institution_id: int, rows: list[dict[str, Any]], by: str) -> dict[str, list[str]]:
    """All-or-nothing: rows are already checked. New emails are invited; academics from the college are confirmed."""
    result: dict[str, list[str]] = {"invited": [], "updated": []}
    now = time.time()
    with db.connection() as conn:
        for row in rows:
            email = _norm(row["email"])
            academics = {key: row.get(key) for key in ACADEMIC_FIELDS if key in row}
            legacy = (row.get("batch_text", ""), row.get("course_text", ""), row.get("specialisation_text", ""))
            existing = _one(conn, "SELECT id, status FROM institution_members WHERE institution_id = ? AND user_email = ? AND role = 'student'",
                            (int(institution_id), email))
            sets = ", ".join(f"{key} = ?" for key in academics)
            if existing:
                status = existing["status"] if existing["status"] in {"active", "invited"} else "invited"
                _q(conn, f"UPDATE institution_members SET {sets + ', ' if sets else ''}batch = ?, course = ?, specialisation = ?, status = ?, "
                         "academics_updated_at = ?, verified_by = ?, verified_at = ? WHERE id = ?",
                   (*academics.values(), *legacy, status, now, _norm(by), now, existing["id"]))
                result["updated"].append(email)
            else:
                columns = ", ".join(academics)
                _insert(conn, f"INSERT INTO institution_members (institution_id, user_email, role, batch, course, specialisation, status, invited_by, "
                              f"invited_at, academics_updated_at, verified_by, verified_at{', ' + columns if columns else ''}) "
                              f"VALUES (?, ?, 'student', ?, ?, ?, 'invited', ?, ?, ?, ?, ?{', ?' * len(academics)})",
                        (int(institution_id), email, *legacy, _norm(by), now, now, _norm(by), now, *academics.values()))
                result["invited"].append(email)
    return result


# ------------------------------------------------------------------ consent
def record_consent(institution_id: int, email: str, action: str, version: int = 0) -> None:
    with db.connection() as conn:
        _insert(conn, "INSERT INTO institution_consents (institution_id, user_email, action, wording_version, wording, at) VALUES (?, ?, ?, ?, ?, ?)",
                (int(institution_id), _norm(email), action, int(version), CONSENT_WORDING if action == "given" else "", time.time()))


def consent_history(institution_id: int, email: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT action, wording_version, at FROM institution_consents WHERE institution_id = ? AND user_email = ? ORDER BY at DESC, id DESC",
                    (int(institution_id), _norm(email)))


def give_consent(email: str, institution_id: int) -> None:
    normalized = _norm(email)
    with db.connection() as conn:
        row = _one(conn, "SELECT id, status FROM institution_members WHERE institution_id = ? AND user_email = ? AND role = 'student'",
                   (int(institution_id), normalized))
        if not row:
            raise LookupError("No invitation from this institution.")
        other = _one(conn, "SELECT institution_id FROM institution_members WHERE user_email = ? AND role = 'student' AND status = 'active' "
                           "AND institution_id <> ?", (normalized, int(institution_id)))
        if other:
            raise ValueError("You already share your progress with another institution. Stop sharing there first.")
        _q(conn, "UPDATE institution_members SET status = 'active', consent_version = ?, joined_at = COALESCE(joined_at, ?), withdrawn_at = NULL "
                 "WHERE id = ?", (CONSENT_VERSION, time.time(), row["id"]))
    record_consent(institution_id, normalized, "given", CONSENT_VERSION)


def decline(email: str, institution_id: int) -> bool:
    with db.connection() as conn:
        changed = _q(conn, "UPDATE institution_members SET status = 'declined', declined_at = ? WHERE institution_id = ? AND user_email = ? "
                           "AND role = 'student' AND status = 'invited'", (time.time(), int(institution_id), _norm(email))).rowcount
    if changed:
        record_consent(institution_id, email, "declined")
    return bool(changed)


def withdraw(email: str, institution_id: int) -> bool:
    with db.connection() as conn:
        changed = _q(conn, "UPDATE institution_members SET status = 'left', withdrawn_at = ? WHERE institution_id = ? AND user_email = ? "
                           "AND role = 'student' AND status = 'active'", (time.time(), int(institution_id), _norm(email))).rowcount
    if changed:
        record_consent(institution_id, email, "withdrawn")
    return bool(changed)


# ------------------------------------------------------------------ score settings and nightly scores
def score_settings(institution_id: int) -> dict[str, Any]:
    from .readiness import default_settings

    with db.connection() as conn:
        row = _one(conn, "SELECT version, weights, cutoffs, active_from, created_by FROM institution_score_settings WHERE institution_id = ? "
                         "ORDER BY version DESC LIMIT 1", (int(institution_id),))
    if not row:
        return default_settings()
    base = default_settings()
    return {"version": int(row["version"]), "weights": {**base["weights"], **_json(row["weights"], {})},
            "cutoffs": {**base["cutoffs"], **_json(row["cutoffs"], {})}, "active_from": row["active_from"], "created_by": row["created_by"]}


def save_score_settings(institution_id: int, weights: dict[str, int], cutoffs: dict[str, int], by: str) -> int:
    version = int(score_settings(institution_id).get("version") or 0) + 1
    with db.connection() as conn:
        _insert(conn, "INSERT INTO institution_score_settings (institution_id, version, weights, cutoffs, active_from, created_by) VALUES (?, ?, ?, ?, ?, ?)",
                (int(institution_id), version, J(weights), J(cutoffs), time.time(), _norm(by)))
    return version


def save_scores(institution_id: int, day: str, scores: dict[str, dict[str, Any]]) -> None:
    now = time.time()
    with db.connection() as conn:
        for email, value in scores.items():
            parts = value["parts"]
            _q(conn, """INSERT INTO institution_readiness (institution_id, user_email, score_date, resume, tests, interviews, consistency, total,
                        level, settings_version, computed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT (institution_id, user_email, score_date) DO UPDATE SET resume = excluded.resume, tests = excluded.tests,
                        interviews = excluded.interviews, consistency = excluded.consistency, total = excluded.total, level = excluded.level,
                        settings_version = excluded.settings_version, computed_at = excluded.computed_at""",
               (int(institution_id), email, day, parts["resume"], parts["tests"], parts["interviews"], parts["consistency"], value["total"],
                value["level"], value["settings_version"], now))


def latest_scores(institution_id: int) -> dict[str, dict[str, Any]]:
    """Each student's newest stored score."""
    with db.connection() as conn:
        rows = _all(conn, "SELECT r.* FROM institution_readiness r JOIN (SELECT user_email, MAX(score_date) AS d FROM institution_readiness "
                          "WHERE institution_id = ? GROUP BY user_email) x ON x.user_email = r.user_email AND x.d = r.score_date "
                          "WHERE r.institution_id = ?", (int(institution_id), int(institution_id)))
    return {row["user_email"]: row for row in rows}


def score_history(institution_id: int, email: str, since_day: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT score_date, total, level FROM institution_readiness WHERE institution_id = ? AND user_email = ? AND score_date >= ? "
                          "ORDER BY score_date", (int(institution_id), _norm(email), since_day))


def scores_since(institution_id: int, since_day: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT user_email, score_date, total FROM institution_readiness WHERE institution_id = ? AND score_date >= ? AND total IS NOT NULL",
                    (int(institution_id), since_day))


def last_computed(institution_id: int) -> float | None:
    """When the newest day's scores were worked out (older days' rows do not count)."""
    with db.connection() as conn:
        row = _one(conn, "SELECT MAX(computed_at) AS t FROM institution_readiness WHERE institution_id = ? AND score_date = "
                         "(SELECT MAX(score_date) FROM institution_readiness WHERE institution_id = ?)", (int(institution_id), int(institution_id)))
    return float(row["t"]) if row and row.get("t") else None


# ------------------------------------------------------------------ follow-ups and notes
def _decode_follow_up(row: dict[str, Any]) -> dict[str, Any]:
    row["reasons"] = _json(row.get("reasons"), [])
    return row


def follow_ups(institution_id: int, *, status: str = "") -> list[dict[str, Any]]:
    sql = "SELECT * FROM institution_follow_ups WHERE institution_id = ?"
    params: tuple[Any, ...] = (int(institution_id),)
    if status == "open":
        sql += " AND status <> 'closed'"
    elif status:
        sql += " AND status = ?"
        params += (status,)
    with db.connection() as conn:
        return [_decode_follow_up(row) for row in _all(conn, sql + " ORDER BY created_at", params)]


def follow_up(institution_id: int, follow_up_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM institution_follow_ups WHERE id = ? AND institution_id = ?", (int(follow_up_id), int(institution_id)))
    return _decode_follow_up(row) if row else None


def open_follow_up_for(institution_id: int, email: str) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM institution_follow_ups WHERE institution_id = ? AND user_email = ? AND status <> 'closed' ORDER BY id DESC LIMIT 1",
                   (int(institution_id), _norm(email)))
    return _decode_follow_up(row) if row else None


def add_follow_up(institution_id: int, email: str, reasons: list[dict[str, str]], *, origin: str, by: str = "",
                  assigned_to: str = "", due_on: str = "") -> int:
    now = time.time()
    with db.connection() as conn:
        return _insert(conn, "INSERT INTO institution_follow_ups (institution_id, user_email, reasons, origin, assigned_to, status, due_on, created_by, "
                             "created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?, ?)",
                       (int(institution_id), _norm(email), J(reasons), origin, _norm(assigned_to) if assigned_to else "", due_on, by, now, now))


def set_follow_up_reasons(follow_up_id: int, reasons: list[dict[str, str]]) -> None:
    with db.connection() as conn:
        _q(conn, "UPDATE institution_follow_ups SET reasons = ?, updated_at = ? WHERE id = ?", (J(reasons), time.time(), int(follow_up_id)))


def update_follow_up(institution_id: int, follow_up_id: int, *, by: str, **changes: Any) -> None:
    sets, params = [], []
    for key in ("assigned_to", "status", "due_on"):
        if key in changes:
            sets.append(f"{key} = ?")
            params.append(changes[key])
    if changes.get("status") == "closed":
        sets += ["closed_at = ?", "closed_by = ?"]
        params += [time.time(), _norm(by)]
    elif "status" in changes:
        sets += ["closed_at = NULL", "closed_by = ''"]
    sets.append("updated_at = ?")
    params.append(time.time())
    with db.connection() as conn:
        _q(conn, f"UPDATE institution_follow_ups SET {', '.join(sets)} WHERE id = ? AND institution_id = ?", (*params, int(follow_up_id), int(institution_id)))


def add_note(institution_id: int, email: str, note: str, author: str, follow_up_id: int = 0) -> int:
    with db.connection() as conn:
        return _insert(conn, "INSERT INTO institution_notes (institution_id, user_email, follow_up_id, author, note, at) VALUES (?, ?, ?, ?, ?, ?)",
                       (int(institution_id), _norm(email), int(follow_up_id), _norm(author), note, time.time()))


def notes(institution_id: int, email: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT id, follow_up_id, author, note, at FROM institution_notes WHERE institution_id = ? AND user_email = ? ORDER BY at DESC, id DESC",
                    (int(institution_id), _norm(email)))


# ------------------------------------------------------------------ job descriptions and matches
def _decode_jd(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("batches", "programme_ids", "batch_ids", "skills"):
        row[key] = _json(row.get(key), [])
    return row


def jobs(institution_id: int) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return [_decode_jd(row) for row in _all(conn, "SELECT * FROM institution_jds WHERE institution_id = ? ORDER BY ts DESC", (int(institution_id),))]


def job(institution_id: int, jd_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT * FROM institution_jds WHERE institution_id = ? AND id = ?", (int(institution_id), int(jd_id)))
    return _decode_jd(row) if row else None


def save_job(institution_id: int, *, company: str, title: str, description: str, file_name: str, skills: list[str], min_cgpa: float | None,
             max_backlogs: int | None, programme_ids: list[int], batch_ids: list[int], closes_on: str, by: str) -> int:
    with db.connection() as conn:
        return _insert(conn, "INSERT INTO institution_jds (institution_id, company, title, description, file_name, batches, created_by, ts, min_cgpa, "
                             "max_backlogs, programme_ids, batch_ids, skills, closes_on, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open')",
                       (int(institution_id), company, title, description, file_name, J([]), _norm(by), time.time(), min_cgpa, max_backlogs,
                        J(programme_ids), J(batch_ids), J(skills), closes_on))


def update_job(institution_id: int, jd_id: int, **changes: Any) -> None:
    sets, params = [], []
    for key, value in changes.items():
        sets.append(f"{key} = ?")
        params.append(J(value) if key in {"programme_ids", "batch_ids", "skills"} else value)
    with db.connection() as conn:
        _q(conn, f"UPDATE institution_jds SET {', '.join(sets)} WHERE institution_id = ? AND id = ?", (*params, int(institution_id), int(jd_id)))
        if {"min_cgpa", "max_backlogs", "programme_ids", "batch_ids", "skills"} & set(changes):
            _q(conn, "UPDATE institution_job_matches SET computed_at = 0 WHERE institution_jd_id = ?", (int(jd_id),))


def matches(jd_id: int) -> dict[str, dict[str, Any]]:
    with db.connection() as conn:
        return {row["user_email"]: row for row in _all(conn, "SELECT * FROM institution_job_matches WHERE institution_jd_id = ?", (int(jd_id),))}


def save_match(jd_id: int, institution_id: int, email: str, *, eligible: bool, reason: str, match_percent: int | None) -> None:
    with db.connection() as conn:
        _q(conn, """INSERT INTO institution_job_matches (institution_jd_id, institution_id, user_email, eligible, reason, match_percent, computed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (institution_jd_id, user_email) DO UPDATE SET eligible = excluded.eligible,
                    reason = excluded.reason, match_percent = excluded.match_percent, computed_at = excluded.computed_at""",
           (int(jd_id), int(institution_id), _norm(email), 1 if eligible else 0, reason, match_percent, time.time()))


def set_shortlist(jd_id: int, email: str, by: str, on: bool) -> bool:
    with db.connection() as conn:
        return bool(_q(conn, "UPDATE institution_job_matches SET shortlisted_by = ?, shortlisted_at = ? WHERE institution_jd_id = ? AND user_email = ?",
                       (_norm(by) if on else "", time.time() if on else None, int(jd_id), _norm(email))).rowcount)


# ------------------------------------------------------------------ offers and final outcomes
def offers(institution_id: int, email: str | None = None) -> list[dict[str, Any]]:
    sql, params = "SELECT * FROM institution_offers WHERE institution_id = ?", (int(institution_id),)
    if email:
        sql, params = sql + " AND user_email = ?", params + (_norm(email),)
    with db.connection() as conn:
        return _all(conn, sql + " ORDER BY created_at DESC", params)


def offer(institution_id: int, offer_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT * FROM institution_offers WHERE institution_id = ? AND id = ?", (int(institution_id), int(offer_id)))


def add_offer(institution_id: int, email: str, values: dict[str, Any], *, entered_by: str, by: str, confirmed: bool) -> int:
    now = time.time()
    with db.connection() as conn:
        return _insert(conn, "INSERT INTO institution_offers (institution_id, user_email, company, role, offered_on, fixed_pay, variable_pay, accepted, "
                             "joining_on, proof_uri, proof_name, entered_by, created_by, created_at, status, confirmed_by, confirmed_at) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (int(institution_id), _norm(email), values["company"], values.get("role", ""), values.get("offered_on", ""),
                        values.get("fixed_pay"), values.get("variable_pay"), 1 if values.get("accepted") else 0, values.get("joining_on", ""),
                        values.get("proof_uri", ""), values.get("proof_name", ""), entered_by, _norm(by), now,
                        "confirmed" if confirmed else "unconfirmed", _norm(by) if confirmed else "", now if confirmed else None))


def update_offer(institution_id: int, offer_id: int, **changes: Any) -> None:
    sets = ", ".join(f"{key} = ?" for key in changes)
    with db.connection() as conn:
        _q(conn, f"UPDATE institution_offers SET {sets} WHERE institution_id = ? AND id = ?", (*changes.values(), int(institution_id), int(offer_id)))


def delete_offer(institution_id: int, offer_id: int) -> bool:
    with db.connection() as conn:
        _q(conn, "UPDATE institution_final_outcomes SET offer_id = 0 WHERE institution_id = ? AND offer_id = ?", (int(institution_id), int(offer_id)))
        return bool(_q(conn, "DELETE FROM institution_offers WHERE institution_id = ? AND id = ?", (int(institution_id), int(offer_id))).rowcount)


def final_outcomes(institution_id: int) -> dict[str, dict[str, Any]]:
    with db.connection() as conn:
        return {row["user_email"]: row for row in _all(conn, "SELECT * FROM institution_final_outcomes WHERE institution_id = ?", (int(institution_id),))}


def set_final_outcome(institution_id: int, email: str, *, batch_id: int, outcome: str, offer_id: int, by: str, confirmed: bool) -> None:
    now = time.time()
    with db.connection() as conn:
        _q(conn, """INSERT INTO institution_final_outcomes (institution_id, user_email, batch_id, outcome, offer_id, entered_by, confirmed_by, confirmed_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (institution_id, user_email) DO UPDATE SET batch_id = excluded.batch_id,
                    outcome = excluded.outcome, offer_id = excluded.offer_id, entered_by = excluded.entered_by,
                    confirmed_by = excluded.confirmed_by, confirmed_at = excluded.confirmed_at, updated_at = excluded.updated_at""",
           (int(institution_id), _norm(email), int(batch_id), outcome, int(offer_id), _norm(by), _norm(by) if confirmed else "",
            now if confirmed else None, now))


# ------------------------------------------------------------------ yearly totals
def yearly_totals(institution_id: int) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT * FROM institution_yearly_totals WHERE institution_id = ? ORDER BY year DESC, programme_id", (int(institution_id),))


def save_yearly_total(institution_id: int, programme_id: int, year: int, values: dict[str, Any], *, source: str, by: str) -> None:
    with db.connection() as conn:
        _q(conn, """INSERT INTO institution_yearly_totals (institution_id, programme_id, year, graduating, placed, higher_studies, median_fixed,
                    median_total, source, saved_by, saved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (institution_id, programme_id, year) DO UPDATE SET graduating = excluded.graduating, placed = excluded.placed,
                    higher_studies = excluded.higher_studies, median_fixed = excluded.median_fixed, median_total = excluded.median_total,
                    source = excluded.source, saved_by = excluded.saved_by, saved_at = excluded.saved_at""",
           (int(institution_id), int(programme_id), int(year), int(values["graduating"]), int(values["placed"]), int(values["higher_studies"]),
            values.get("median_fixed"), values.get("median_total"), source, _norm(by), time.time()))


# ------------------------------------------------------------------ access log
def log(institution_id: int, staff_email: str, action: str, user_email: str = "", detail: str = "") -> None:
    with db.connection() as conn:
        _insert(conn, "INSERT INTO institution_access_log (institution_id, staff_email, user_email, action, detail, at) VALUES (?, ?, ?, ?, ?, ?)",
                (int(institution_id), _norm(staff_email), _norm(user_email) if user_email else "", action, detail[:300], time.time()))


def access_log(institution_id: int, limit: int = 200) -> list[dict[str, Any]]:
    with db.connection() as conn:
        return _all(conn, "SELECT staff_email, user_email, action, detail, at FROM institution_access_log WHERE institution_id = ? ORDER BY at DESC, id DESC LIMIT ?",
                    (int(institution_id), int(limit)))


def set_institution(institution_id: int, **changes: Any) -> None:
    sets = ", ".join(f"{key} = ?" for key in changes)
    with db.connection() as conn:
        _q(conn, f"UPDATE institutions SET {sets} WHERE id = ?", (*changes.values(), int(institution_id)))


def institution(institution_id: int) -> dict[str, Any] | None:
    with db.connection() as conn:
        return _one(conn, "SELECT id, name, city, status, salary_basis, created_at FROM institutions WHERE id = ?", (int(institution_id),))


def all_institution_ids() -> list[int]:
    with db.connection() as conn:
        return [int(row["id"]) for row in _all(conn, "SELECT id FROM institutions WHERE status <> 'closed' ORDER BY id")]
