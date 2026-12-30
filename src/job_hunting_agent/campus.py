"""The institutional dashboard: who sees what, and every number on its screens.

Every request is checked here on the server:
- the college comes from the staff member's own membership (Kairoz admins pick one),
- a programme director only ever sees their own programme,
- only students who agreed to share are shown, checked at the time of each request,
- Deans see everything and change nothing.
"""

from __future__ import annotations

import csv
import io
import re
import statistics
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from . import access, campus_db, readiness

LOCAL = ZoneInfo("Asia/Kolkata")
STALE_SECONDS = 26 * 3600
INACTIVE_DAYS = 21
NOT_ASSESSED_DAYS = 14
DROP_POINTS = 10
DROP_WINDOW_DAYS = 30
ACTIVE_DAYS = 7
PAGE_SIZE = 50
_compute_lock = threading.Lock()


class Denied(Exception):
    """The signed-in person may not do this."""


# ------------------------------------------------------------------ who is looking
@dataclass
class Viewer:
    email: str
    institution_id: int
    institution_name: str
    role: str                 # head, staff, dean, director or kairoz (a Kairoz admin)
    actual_role: str
    programme_id: int = 0     # a director's programme
    previewing: bool = False

    @property
    def can_edit(self) -> bool:            # follow-ups, jobs, shortlists, offers, imports
        return self.role in {"head", "staff", "kairoz"}

    @property
    def can_confirm(self) -> bool:         # academic details and offers
        return self.role in {"head", "staff", "kairoz"}

    @property
    def can_note(self) -> bool:
        return self.role in {"head", "staff", "director", "kairoz"}

    @property
    def can_settings(self) -> bool:
        return self.role in {"head", "kairoz"}

    @property
    def can_preview(self) -> bool:
        return self.actual_role in {"head", "kairoz"}

    @property
    def role_name(self) -> str:
        return "Kairoz admin" if self.role == "kairoz" else campus_db.STAFF_ROLE_NAMES[self.role]

    def require(self, permission: str) -> None:
        if not getattr(self, permission):
            raise Denied("Your role cannot do this.")


def viewer_for(email: str, *, college: int = 0, preview: str = "", preview_programme: int = 0) -> Viewer:
    """The college comes from the person's own membership; only Kairoz admins may choose one."""
    if access.is_admin(email):
        ids = campus_db.all_institution_ids()
        chosen = college if college in ids else (ids[0] if ids else 0)
        record = campus_db.institution(chosen) if chosen else None
        if not record:
            raise Denied("No college has been set up yet.")
        viewer = Viewer(email, int(record["id"]), record["name"], "kairoz", "kairoz")
    else:
        places = campus_db.staff_institutions(email)
        if not places:
            raise Denied("Only a college's placement team can open this.")
        place = next((item for item in places if int(item["id"]) == int(college)), places[0])
        role = place.get("staff_role") or "head"
        viewer = Viewer(email, int(place["id"]), place["name"], role, role, int(place.get("programme_id") or 0))
    if preview and viewer.can_preview and preview in campus_db.STAFF_ROLES and preview != viewer.role:
        programme = 0
        if preview == "director":
            valid = {int(item["id"]) for item in campus_db.programmes(viewer.institution_id)}
            programme = int(preview_programme) if int(preview_programme) in valid else 0
            if not programme:
                raise Denied("Choose a programme to view as its director.")
        viewer = Viewer(viewer.email, viewer.institution_id, viewer.institution_name, preview, viewer.actual_role, programme, True)
    if viewer.role == "director" and not viewer.programme_id:
        raise Denied("Your programme has not been set. Ask the placement cell head.")
    return viewer


# ------------------------------------------------------------------ dates
def today(now: float | None = None) -> str:
    return datetime.fromtimestamp(now or time.time(), LOCAL).strftime("%Y-%m-%d")


def day_minus(day: str, days: int) -> str:
    return (datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=LOCAL) - timedelta(days=days)).strftime("%Y-%m-%d")


def iso(value: float | None) -> str:
    return datetime.fromtimestamp(float(value), tz=UTC).isoformat() if value else ""


# ------------------------------------------------------------------ nightly scores and follow-ups
def consenting(institution_id: int) -> list[dict[str, Any]]:
    return [row for row in campus_db.members(institution_id) if row["status"] == "active"]


def compute_institution(institution_id: int, now: float | None = None) -> int:
    """Score every consenting student and refresh the follow-up list. Safe to run twice."""
    now = now or time.time()
    rows = consenting(institution_id)
    if not rows:
        return 0
    settings = campus_db.score_settings(institution_id)
    scores = readiness.for_students([row["user_email"] for row in rows], settings, now)
    campus_db.save_scores(institution_id, today(now), scores)
    refresh_follow_ups(institution_id, rows, scores, now)
    return len(scores)


def compute_all(now: float | None = None) -> int:
    with _compute_lock:
        return sum(compute_institution(institution_id, now) for institution_id in campus_db.all_institution_ids())


def ensure_scores(institution_id: int, now: float | None = None) -> None:
    """Before the first nightly run, or for a student who just joined: score now."""
    now = now or time.time()
    last = campus_db.last_computed(institution_id)
    stored = campus_db.latest_scores(institution_id)
    missing = [row for row in consenting(institution_id) if row["user_email"] not in stored]
    if last is None or now - last > STALE_SECONDS:
        with _compute_lock:
            compute_institution(institution_id, now)
    elif missing:
        settings = campus_db.score_settings(institution_id)
        campus_db.save_scores(institution_id, today(now), readiness.for_students([row["user_email"] for row in missing], settings, now))


def nightly_due(now: float | None = None) -> bool:
    """Between 2 and 4 am India time, once a day (the worker asks every few seconds)."""
    moment = datetime.fromtimestamp(now or time.time(), LOCAL)
    return 2 <= moment.hour < 4


def run_nightly_once(now: float | None = None) -> bool:
    """Called by the worker. A row in app_settings makes sure one worker runs it once per night."""
    from . import db
    from .ops_db import _one, _q

    now = now or time.time()
    if not nightly_due(now):
        return False
    day = today(now)
    with db.connection() as conn:
        if db.IS_POSTGRES:
            conn.execute("SELECT pg_advisory_xact_lock(4815162346)")
        row = _one(conn, "SELECT value FROM app_settings WHERE key = 'readiness_nightly'")
        if row and row["value"] == day:
            return False
        if row:
            _q(conn, "UPDATE app_settings SET value = ?, updated_by = 'worker', updated_at = ? WHERE key = 'readiness_nightly'", (day, now))
        else:
            _q(conn, "INSERT INTO app_settings (key, value, updated_by, updated_at) VALUES ('readiness_nightly', ?, 'worker', ?)", (day, now))
    compute_all(now)
    return True


def _registered_days(row: dict[str, Any], now: float) -> int | None:
    start = readiness.ts(row.get("registered_at")) or readiness.ts(row.get("joined_at"))
    return int((now - start) // 86400) if start else None


def current_reasons(row: dict[str, Any], value: dict[str, Any], best_recent: int | None, now: float) -> list[dict[str, str]]:
    reasons = []
    days = value.get("days_inactive")
    if days is None:
        joined = _registered_days(row, now)
        days = joined if joined is not None and joined >= INACTIVE_DAYS else None
    if days is not None and days >= INACTIVE_DAYS:
        reasons.append({"code": "inactive", "text": f"No activity for {days} days"})
    if value.get("level") == "needs_attention":
        reasons.append({"code": "needs_attention", "text": f"Score is {value['total']}"})
    if value.get("total") is not None and best_recent is not None and best_recent - value["total"] >= DROP_POINTS:
        reasons.append({"code": "score_drop", "text": f"Score fell {best_recent - value['total']} points in {DROP_WINDOW_DAYS} days"})
    registered = _registered_days(row, now)
    if value.get("level") == "not_assessed" and registered is not None and registered >= NOT_ASSESSED_DAYS:
        reasons.append({"code": "not_assessed", "text": f"Registered {registered} days ago, not assessed"})
    return reasons


def refresh_follow_ups(institution_id: int, rows: list[dict[str, Any]], scores: dict[str, dict[str, Any]], now: float) -> None:
    """Add students who need help; a student already on the list is not added twice for the same reason.
    Automatic reasons that no longer apply are dropped; an untouched automatic case with none left closes itself."""
    since = day_minus(today(now), DROP_WINDOW_DAYS)
    best: dict[str, int] = {}
    for item in campus_db.scores_since(institution_id, since):
        best[item["user_email"]] = max(best.get(item["user_email"], -1), int(item["total"]))
    for row in rows:
        email = row["user_email"]
        value = scores.get(email)
        if not value:
            continue
        reasons = current_reasons(row, value, best.get(email), now)
        case = campus_db.open_follow_up_for(institution_id, email)
        if case:
            manual = [item for item in case["reasons"] if item.get("code") == "other"]
            merged = manual + reasons
            if merged != case["reasons"]:
                if merged:
                    campus_db.set_follow_up_reasons(case["id"], merged)
                elif case["origin"] == "auto" and not case["assigned_to"] and case["status"] == "open" and not _has_notes(institution_id, case):
                    campus_db.update_follow_up(institution_id, case["id"], by="system", status="closed")   # the student caught up
        elif reasons:
            campus_db.add_follow_up(institution_id, email, reasons, origin="auto", by="system")


def _has_notes(institution_id: int, case: dict[str, Any]) -> bool:
    return any(note["follow_up_id"] == case["id"] for note in campus_db.notes(institution_id, case["user_email"]))


# ------------------------------------------------------------------ students in view
def _lookups(institution_id: int) -> tuple[dict[int, dict], dict[int, dict]]:
    programmes = {int(row["id"]): row for row in campus_db.programmes(institution_id, include_inactive=True)}
    batches = {int(row["id"]): row for row in campus_db.batches(institution_id, include_inactive=True)}
    return programmes, batches


def _name(row: dict[str, Any]) -> str:
    details = access.details_for(row["user_email"]) or {}
    return str(details.get("name") or row.get("display_name") or "")


def in_scope(viewer: Viewer, row: dict[str, Any]) -> bool:
    return viewer.role != "director" or int(row.get("programme_id") or 0) == viewer.programme_id


def scoped_members(viewer: Viewer) -> list[dict[str, Any]]:
    return [row for row in campus_db.members(viewer.institution_id) if in_scope(viewer, row)]


def student_rows(viewer: Viewer, now: float | None = None) -> list[dict[str, Any]]:
    """Consenting students the viewer may see, with their latest stored score."""
    now = now or time.time()
    ensure_scores(viewer.institution_id, now)
    programmes, batches = _lookups(viewer.institution_id)
    stored = campus_db.latest_scores(viewer.institution_id)
    cases = {case["user_email"]: case for case in campus_db.follow_ups(viewer.institution_id, status="open")}
    activity = readiness.inputs([row["user_email"] for row in scoped_members(viewer) if row["status"] == "active"], now)
    out = []
    for row in scoped_members(viewer):
        if row["status"] != "active":
            continue
        email = row["user_email"]
        score = stored.get(email) or {}
        last = (activity.get(email) or {}).get("last_active")
        out.append({
            "id": int(row["id"]), "email": email, "name": _name(row), "roll_no": row.get("roll_no") or "",
            "programme_id": int(row.get("programme_id") or 0), "programme": campus_db.programme_label(programmes.get(int(row.get("programme_id") or 0))),
            "batch_id": int(row.get("batch_id") or 0), "batch": campus_db.batch_label(batches.get(int(row.get("batch_id") or 0))),
            "level": score.get("level") or "not_assessed", "score": score.get("total"),
            "last_active": iso(last), "days_inactive": int((now - last) // 86400) if last else None,
            "verified": bool(row.get("verified_at")), "follow_up": bool(cases.get(email)),
            "consent_version": int(row.get("consent_version") or 0),
        })
    return out


def filter_rows(rows: list[dict[str, Any]], params: dict[str, Any]) -> list[dict[str, Any]]:
    query = str(params.get("q") or "").strip().lower()
    level = str(params.get("level") or "")
    programme, batch = int(params.get("programme") or 0), int(params.get("batch") or 0)
    active, follow_up, verified = str(params.get("active") or ""), str(params.get("follow_up") or ""), str(params.get("verified") or "")
    out = []
    for row in rows:
        if query and query not in f"{row['name']} {row['email']} {row['roll_no']}".lower():
            continue
        if level and row["level"] != level:
            continue
        if programme and row["programme_id"] != programme:
            continue
        if batch and row["batch_id"] != batch:
            continue
        if active == "7" and not (row["days_inactive"] is not None and row["days_inactive"] < ACTIVE_DAYS):
            continue
        if follow_up == "1" and not row["follow_up"]:
            continue
        if verified in {"yes", "no"} and row["verified"] != (verified == "yes"):
            continue
        out.append(row)
    order = str(params.get("sort") or "name")
    keys: dict[str, Callable[[dict[str, Any]], Any]] = {
        "name": lambda row: (row["name"] or row["email"]).lower(),
        "score": lambda row: (row["score"] is None, -(row["score"] or 0)),
        "score_low": lambda row: (row["score"] is None, row["score"] or 0),
        "activity": lambda row: (row["days_inactive"] is None, -(row["days_inactive"] or 0)),
    }
    return sorted(out, key=keys.get(order, keys["name"]))


def invitation_rows(viewer: Viewer, params: dict[str, Any]) -> list[dict[str, Any]]:
    """The invitation list a college uploaded: email and status only, never data of someone who has not agreed."""
    programmes, batches = _lookups(viewer.institution_id)
    registered = str(params.get("registered") or "")
    status = str(params.get("status") or "")
    out = []
    for row in scoped_members(viewer):
        is_registered = bool(row.get("registered_at"))
        if registered == "yes" and not is_registered:
            continue
        if status and row["status"] != status:
            continue
        out.append({"id": int(row["id"]), "email": row["user_email"], "status": row["status"], "registered": is_registered,
                    "roll_no": row.get("roll_no") or "",
                    "programme": campus_db.programme_label(programmes.get(int(row.get("programme_id") or 0))),
                    "batch": campus_db.batch_label(batches.get(int(row.get("batch_id") or 0))), "invited_at": iso(row.get("invited_at"))})
    return sorted(out, key=lambda row: row["email"])


# ------------------------------------------------------------------ overview
def overview(viewer: Viewer, params: dict[str, Any], now: float | None = None) -> dict[str, Any]:
    now = now or time.time()
    programme, batch = int(params.get("programme") or 0), int(params.get("batch") or 0)

    def in_filter(row: dict[str, Any]) -> bool:
        return (not programme or int(row.get("programme_id") or 0) == programme) and (not batch or int(row.get("batch_id") or 0) == batch)

    members = [row for row in scoped_members(viewer) if in_filter(row)]
    students = filter_rows(student_rows(viewer, now), {"programme": programme, "batch": batch})
    levels = {level: sum(1 for row in students if row["level"] == level) for level in readiness.LEVELS}
    help_rows = follow_up_rows(viewer, {"status": "open", "programme": programme, "batch": batch}, now)
    open_jobs = []
    for jd in campus_db.jobs(viewer.institution_id):
        if not job_open(jd, now):
            continue
        open_jobs.append({"id": int(jd["id"]), "title": jd.get("title") or "", "company": jd.get("company") or "",
                          "eligible": sum(1 for item in job_matches(viewer, jd, None, now)["eligible"])})
    agreed = sum(1 for row in members if row["status"] == "active")
    return {
        "levels": levels, "ready": levels["job_ready"], "students": len(students),
        "invited": len(members), "registered": sum(1 for row in members if row.get("registered_at")),
        "agreed": agreed, "not_agreed": len(members) - agreed,
        "active_7": sum(1 for row in students if row["days_inactive"] is not None and row["days_inactive"] < ACTIVE_DAYS),
        "help": help_rows[:5], "help_total": len(help_rows), "jobs": open_jobs[:5], "jobs_total": len(open_jobs),
        "updated_at": iso(campus_db.last_computed(viewer.institution_id)),
    }


def nav_counts(viewer: Viewer, now: float | None = None) -> dict[str, int]:
    now = now or time.time()
    return {"students": len(student_rows(viewer, now)), "follow_up": len(follow_up_rows(viewer, {"status": "open"}, now)),
            "jobs": sum(1 for jd in campus_db.jobs(viewer.institution_id) if job_open(jd, now))}


# ------------------------------------------------------------------ one student
def visible_member(viewer: Viewer, member_id: int) -> dict[str, Any]:
    """Checked on every request: in this college, in the viewer's programme, and still sharing."""
    row = campus_db.member(viewer.institution_id, member_id)
    if not row or not in_scope(viewer, row):
        raise LookupError("Student not found.")
    if row["status"] != "active":
        raise PermissionError("This student has not agreed to share, or has stopped sharing.")
    return row


def student_record(viewer: Viewer, member_id: int, now: float | None = None) -> dict[str, Any]:
    now = now or time.time()
    row = visible_member(viewer, member_id)
    email = row["user_email"]
    programmes, batches = _lookups(viewer.institution_id)
    settings = campus_db.score_settings(viewer.institution_id)
    live = readiness.for_student(email, settings, now)
    details = access.details_for(email) or {}
    case = campus_db.open_follow_up_for(viewer.institution_id, email)
    outcome = campus_db.final_outcomes(viewer.institution_id).get(email)
    history = campus_db.score_history(viewer.institution_id, email, day_minus(today(now), 90))
    return {
        "id": int(row["id"]), "email": email, "name": _name(row), "mobile": details.get("mobile") or "",
        "roll_no": row.get("roll_no") or "",
        "programme_id": int(row.get("programme_id") or 0), "programme": campus_db.programme_label(programmes.get(int(row.get("programme_id") or 0))),
        "batch_id": int(row.get("batch_id") or 0), "batch": campus_db.batch_label(batches.get(int(row.get("batch_id") or 0))),
        "academics": {key: row.get(key) for key in campus_db.ACADEMIC_FIELDS},
        "career_plan_name": campus_db.CAREER_PLAN_NAMES.get(row.get("career_plan") or "", ""),
        "verified_by": row.get("verified_by") or "", "verified_at": iso(row.get("verified_at")),
        "academics_updated_at": iso(row.get("academics_updated_at")),
        "readiness": {**live, "last_active": iso(live.get("last_active")), "missing_text": readiness.missing_text(live["missing"])},
        "history": history,
        "resume_available": int(row.get("consent_version") or 0) >= campus_db.CONSENT_VERSION,
        "consent_version": int(row.get("consent_version") or 0),
        "consent": [{**item, "at": iso(item["at"])} for item in campus_db.consent_history(viewer.institution_id, email)],
        "follow_up": _case_out(case) if case else None,
        "notes": [{**note, "at": iso(note["at"])} for note in campus_db.notes(viewer.institution_id, email)],
        "offers": [_offer_out(item) for item in campus_db.offers(viewer.institution_id, email)],
        "outcome": {**outcome, "confirmed_at": iso(outcome.get("confirmed_at")),
                    "name": campus_db.OUTCOME_NAMES.get(outcome["outcome"], "")} if outcome else None,
    }


def _offer_out(item: dict[str, Any]) -> dict[str, Any]:
    keep = ("id", "company", "role", "offered_on", "fixed_pay", "variable_pay", "joining_on", "proof_name", "entered_by", "status", "confirmed_by")
    return {**{key: item.get(key) for key in keep}, "accepted": bool(item.get("accepted")), "has_proof": bool(item.get("proof_uri")),
            "confirmed_at": iso(item.get("confirmed_at")), "created_at": iso(item.get("created_at"))}


# ------------------------------------------------------------------ academic details
def _number(value: Any, label: str, low: float, high: float, *, whole: bool = False) -> float | int | None:
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        raise ValueError(f"{label} must be a number.") from None
    if not low <= number <= high:
        raise ValueError(f"{label} must be from {low:g} to {high:g}.")
    if whole:
        if number != int(number):
            raise ValueError(f"{label} must be a whole number.")
        return int(number)
    return round(number, 2)


def clean_academics(institution_id: int, payload: dict[str, Any], *, member_id: int = 0, require: bool = True) -> dict[str, Any]:
    programmes = {int(row["id"]) for row in campus_db.programmes(institution_id)}
    batches = {int(row["id"]): row for row in campus_db.batches(institution_id)}
    roll = campus_db.clean(payload.get("roll_no"), 30)
    try:
        programme_id = int(payload.get("programme_id") or 0)
        batch_id = int(payload.get("batch_id") or 0)
    except (TypeError, ValueError):
        raise ValueError("Choose your programme and batch from the list.") from None
    if require and not roll:
        raise ValueError("Enter your roll number or student ID.")
    if roll and campus_db.roll_taken(institution_id, roll, member_id):
        raise ValueError(f"Roll number {roll} is already used by another student of this college.")
    if require and programme_id not in programmes:
        raise ValueError("Choose your programme and specialisation from the list.")
    if require and batch_id not in batches:
        raise ValueError("Choose your batch from the list.")
    if batch_id in batches and int(batches[batch_id]["programme_id"] or 0) not in {0, programme_id}:
        raise ValueError("This batch belongs to another programme.")
    scale = _number(payload.get("cgpa_scale") or 10, "CGPA scale", 4, 100)
    if scale not in {4.0, 5.0, 10.0, 100.0}:
        raise ValueError("CGPA scale must be 4, 5, 10 or 100 (percentage).")
    cgpa = _number(payload.get("cgpa"), "CGPA", 0, scale or 10)
    if require and cgpa is None:
        raise ValueError("Enter your current CGPA or percentage.")
    plan = str(payload.get("career_plan") or "")
    if plan and plan not in campus_db.CAREER_PLANS:
        raise ValueError("Choose job, higher studies or own venture.")
    if require and not plan:
        raise ValueError("Choose your plan after graduation.")
    return {
        "roll_no": roll, "programme_id": programme_id, "batch_id": batch_id, "cgpa": cgpa, "cgpa_scale": scale,
        "marks_10": _number(payload.get("marks_10"), "Class 10 marks", 0, 100),
        "marks_12": _number(payload.get("marks_12"), "Class 12 marks", 0, 100),
        "marks_graduation": _number(payload.get("marks_graduation"), "Graduation marks", 0, 100),
        "backlogs": _number(payload.get("backlogs") if str(payload.get("backlogs") or "").strip() else 0, "Active backlogs", 0, 50, whole=True),
        "work_months": _number(payload.get("work_months") if str(payload.get("work_months") or "").strip() else 0, "Work experience", 0, 600, whole=True),
        "career_plan": plan,
    }


def legacy_text(institution_id: int, values: dict[str, Any]) -> dict[str, str]:
    """Keep the old batch / course / specialisation text in step, for older reports."""
    programmes, batches = _lookups(institution_id)
    programme = programmes.get(int(values.get("programme_id") or 0)) or {}
    return {"batch": campus_db.batch_label(batches.get(int(values.get("batch_id") or 0))), "course": programme.get("name", ""),
            "specialisation": programme.get("specialisation", "")}


def cgpa_on_ten(row: dict[str, Any]) -> float | None:
    if row.get("cgpa") is None:
        return None
    scale = float(row.get("cgpa_scale") or 10)
    return round(float(row["cgpa"]) * 10 / scale, 2)


# ------------------------------------------------------------------ student list import
IMPORT_COLUMNS = ("email", "roll_no", "programme", "specialisation", "batch", "cgpa", "cgpa_scale", "marks_10", "marks_12",
                  "marks_graduation", "backlogs")
_HEADER_ALIASES = {"roll": "roll_no", "roll number": "roll_no", "student id": "roll_no", "roll no": "roll_no", "e-mail": "email",
                   "class 10": "marks_10", "class 12": "marks_12", "graduation": "marks_graduation", "active backlogs": "backlogs",
                   "cgpa scale": "cgpa_scale", "scale": "cgpa_scale"}


def parse_import(institution_id: int, text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Rows to import, or every problem found. A list with any problem is rejected as a whole."""
    from .db import normalize_email

    reader = csv.reader(io.StringIO(text.strip()))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return [], ["The file is empty."]
    head = [_HEADER_ALIASES.get(cell.strip().lower(), cell.strip().lower().replace(" ", "_")) for cell in rows[0]]
    if "email" not in head:
        return [], ["The first row must name the columns, starting with email. Columns: " + ", ".join(IMPORT_COLUMNS) + "."]
    unknown = [name for name in head if name and name not in IMPORT_COLUMNS]
    if unknown:
        return [], [f"Unknown column: {', '.join(unknown)}. Use: {', '.join(IMPORT_COLUMNS)}."]
    programmes = campus_db.programmes(institution_id)
    batches = campus_db.batches(institution_id)
    existing = {row["user_email"]: row for row in campus_db.members(institution_id)}
    staff_emails = {row["user_email"] for row in campus_db.staff(institution_id)}
    errors: list[str] = []
    seen_email: dict[str, int] = {}
    seen_roll: dict[str, int] = {}
    out = []
    for number, cells in enumerate(rows[1:], start=2):
        item = {head[i]: cells[i].strip() for i in range(min(len(head), len(cells))) if head[i]}
        problems = []
        email = item.get("email", "")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            problems.append(f"email '{email}' is not valid")
        else:
            email = normalize_email(email)
            if email in seen_email:
                problems.append(f"email {email} is also on row {seen_email[email]}")
            seen_email.setdefault(email, number)
            if email in staff_emails:
                problems.append(f"{email} is a staff member of this college")
        roll = campus_db.clean(item.get("roll_no"), 30)
        if roll:
            if roll.lower() in seen_roll:
                problems.append(f"roll number {roll} is also on row {seen_roll[roll.lower()]}")
            seen_roll.setdefault(roll.lower(), number)
            owner = next((row for row in existing.values() if (row.get("roll_no") or "").lower() == roll.lower()), None)
            if owner and owner["user_email"] != email:
                problems.append(f"roll number {roll} already belongs to {owner['user_email']}")
        values: dict[str, Any] = {"email": email, "roll_no": roll}
        name = campus_db.clean(item.get("programme"), 60)
        if name:
            spec = campus_db.clean(item.get("specialisation"), 60).lower()
            match = next((row for row in programmes if row["name"].lower() == name.lower() and (row["specialisation"] or "").lower() == spec), None)
            if not match:
                label = f"{name} {item.get('specialisation', '')}".strip()
                problems.append(f"programme '{label}' is not in your programme list (Settings)")
            else:
                values["programme_id"] = int(match["id"])
        batch_text = item.get("batch", "")
        if batch_text:
            years = re.findall(r"\d{4}", batch_text)
            match = next((row for row in batches if len(years) == 2 and row["start_year"] == int(years[0]) and row["end_year"] == int(years[1])
                          and int(row["programme_id"] or 0) in {0, values.get("programme_id", 0)}), None)
            if not match:
                problems.append(f"batch '{batch_text}' is not in your batch list (Settings); write it like 2025-2027")
            else:
                values["batch_id"] = int(match["id"])
        try:
            scale = _number(item.get("cgpa_scale") or 10, "CGPA scale", 4, 100)
            if scale not in {4.0, 5.0, 10.0, 100.0}:
                raise ValueError("CGPA scale must be 4, 5, 10 or 100")
            if item.get("cgpa"):
                values["cgpa"], values["cgpa_scale"] = _number(item.get("cgpa"), "CGPA", 0, scale), scale
            for key, label in (("marks_10", "Class 10 marks"), ("marks_12", "Class 12 marks"), ("marks_graduation", "Graduation marks")):
                if item.get(key):
                    values[key] = _number(item[key], label, 0, 100)
            if item.get("backlogs"):
                values["backlogs"] = _number(item["backlogs"], "Active backlogs", 0, 50, whole=True)
        except ValueError as exc:
            problems.append(str(exc).rstrip(".").lower())
        if problems:
            errors.append(f"Row {number}: " + "; ".join(problems) + ".")
        else:
            values.update({f"{key}_text": value for key, value in legacy_text(institution_id, values).items()})
            out.append(values)
    if len(out) + len(errors) > 1000:
        return [], ["Upload up to 1000 students at a time."]
    return ([] if errors else out), errors


# ------------------------------------------------------------------ follow-ups
def _case_out(case: dict[str, Any]) -> dict[str, Any]:
    return {"id": int(case["id"]), "reasons": case["reasons"], "reason_text": ". ".join(item["text"] for item in case["reasons"]),
            "origin": case["origin"], "assigned_to": case["assigned_to"], "status": case["status"], "due_on": case["due_on"],
            "created_at": iso(case["created_at"]), "updated_at": iso(case["updated_at"]), "closed_at": iso(case.get("closed_at")),
            "closed_by": case.get("closed_by") or ""}


def follow_up_rows(viewer: Viewer, params: dict[str, Any], now: float | None = None) -> list[dict[str, Any]]:
    now = now or time.time()
    members = {row["user_email"]: row for row in scoped_members(viewer) if row["status"] == "active"}
    programmes, batches = _lookups(viewer.institution_id)
    stored = campus_db.latest_scores(viewer.institution_id)
    status = str(params.get("status") or "open")
    assigned = str(params.get("assigned") or "")
    programme, batch = int(params.get("programme") or 0), int(params.get("batch") or 0)
    out = []
    for case in campus_db.follow_ups(viewer.institution_id, status=status):
        row = members.get(case["user_email"])
        if not row:
            continue      # outside the viewer's programme, or no longer sharing
        if programme and int(row.get("programme_id") or 0) != programme:
            continue
        if batch and int(row.get("batch_id") or 0) != batch:
            continue
        if assigned == "me" and case["assigned_to"] != viewer.email:
            continue
        if assigned == "none" and case["assigned_to"]:
            continue
        score = stored.get(case["user_email"]) or {}
        out.append({**_case_out(case), "member_id": int(row["id"]), "email": case["user_email"], "name": _name(row),
                    "programme": campus_db.programme_label(programmes.get(int(row.get("programme_id") or 0))),
                    "batch": campus_db.batch_label(batches.get(int(row.get("batch_id") or 0))),
                    "level": score.get("level") or "not_assessed", "score": score.get("total"),
                    "overdue": bool(case["due_on"] and case["status"] != "closed" and case["due_on"] < today(now))})
    order = {"open": 0, "in_progress": 1, "closed": 2}
    # Overdue and dated first, then the students with the most reasons.
    return sorted(out, key=lambda row: (order.get(row["status"], 3), row["due_on"] or "9999", -len(row["reasons"]), row["created_at"]))


# ------------------------------------------------------------------ job descriptions
def job_open(jd: dict[str, Any], now: float | None = None) -> bool:
    return (jd.get("status") or "open") == "open" and (not jd.get("closes_on") or jd["closes_on"] >= today(now))


def eligibility(jd: dict[str, Any], row: dict[str, Any], programmes: dict[int, dict], batches: dict[int, dict]) -> list[str]:
    """Fixed rules first, using details the college has confirmed. Returns the reasons a student is not eligible."""
    reasons = []
    programme_id, batch_id = int(row.get("programme_id") or 0), int(row.get("batch_id") or 0)
    wanted_programmes = [int(item) for item in jd.get("programme_ids") or []]
    wanted_batches = [int(item) for item in jd.get("batch_ids") or []]
    if wanted_programmes and programme_id not in wanted_programmes:
        have = campus_db.programme_label(programmes.get(programme_id)) or "not set"
        reasons.append(f"Programme {have}, job is for {', '.join(campus_db.programme_label(programmes.get(item)) for item in wanted_programmes)}")
    if wanted_batches and batch_id not in wanted_batches:
        have = campus_db.batch_label(batches.get(batch_id)) or "not set"
        reasons.append(f"Batch {have}, job is for {', '.join(campus_db.batch_label(batches.get(item)) for item in wanted_batches)}")
    needs_academics = jd.get("min_cgpa") is not None or jd.get("max_backlogs") is not None
    if needs_academics and not row.get("verified_at"):
        reasons.append("Academic details not confirmed yet")
    elif needs_academics:
        if jd.get("min_cgpa") is not None:
            value = cgpa_on_ten(row)
            if value is None:
                reasons.append("CGPA not given")
            elif value < float(jd["min_cgpa"]):
                reasons.append(f"CGPA {value:g}, needs {float(jd['min_cgpa']):g}")
        if jd.get("max_backlogs") is not None:
            count = int(row.get("backlogs") or 0)
            if count > int(jd["max_backlogs"]):
                reasons.append(f"{count} active backlog{'s' if count != 1 else ''}, allowed {int(jd['max_backlogs'])}")
    return reasons


def job_matches(viewer: Viewer, jd: dict[str, Any], evidence: Callable[[str], tuple[list[str], str]] | None,
                now: float | None = None) -> dict[str, list[dict[str, Any]]]:
    """Eligible students with the existing skill-match percentage and their readiness level, kept apart;
    and every ineligible student with the reason."""
    from .job_prep import analyse

    now = now or time.time()
    programmes, batches = _lookups(viewer.institution_id)
    stored = campus_db.latest_scores(viewer.institution_id)
    saved = campus_db.matches(int(jd["id"]))
    eligible, ineligible = [], []
    for row in scoped_members(viewer):
        if row["status"] != "active":
            continue
        email = row["user_email"]
        reasons = eligibility(jd, row, programmes, batches)
        previous = saved.get(email)
        percent = previous.get("match_percent") if previous else None
        fresh = previous and now - float(previous.get("computed_at") or 0) < 12 * 3600
        if not reasons and evidence and not (fresh and percent is not None):
            try:
                skills, text = evidence(email)
            except Exception:
                skills, text = [], ""
            # No resume or skills yet: no match figure, rather than a misleading 0%.
            percent = int(analyse(jd["description"], skills, text)["match_percent"]) if (skills or text.strip()) else None
        if evidence and (not fresh or bool(previous.get("eligible")) != (not reasons) or (not reasons and previous.get("match_percent") is None)):
            campus_db.save_match(int(jd["id"]), viewer.institution_id, email, eligible=not reasons, reason="; ".join(reasons),
                                 match_percent=percent if not reasons else None)
        score = stored.get(email) or {}
        item = {"member_id": int(row["id"]), "email": email, "name": _name(row),
                "programme": campus_db.programme_label(programmes.get(int(row.get("programme_id") or 0))),
                "batch": campus_db.batch_label(batches.get(int(row.get("batch_id") or 0))),
                "level": score.get("level") or "not_assessed", "score": score.get("total"),
                "match_percent": percent if not reasons else None,
                "shortlisted": bool(previous and previous.get("shortlisted_at")),
                "shortlisted_by": (previous or {}).get("shortlisted_by") or ""}
        if reasons:
            ineligible.append({**item, "reason": "; ".join(reasons)})
        else:
            eligible.append(item)
    eligible.sort(key=lambda item: (-(item["match_percent"] or 0), (item["name"] or item["email"]).lower()))
    ineligible.sort(key=lambda item: (item["name"] or item["email"]).lower())
    return {"eligible": eligible, "ineligible": ineligible}


def parse_job_rules(institution_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    programmes = {int(row["id"]) for row in campus_db.programmes(institution_id)}
    batches = {int(row["id"]) for row in campus_db.batches(institution_id)}

    def ids(value: Any, valid: set[int], label: str) -> list[int]:
        if isinstance(value, str):
            value = [item for item in re.split(r"[,\s]+", value) if item]
        try:
            chosen = sorted({int(item) for item in value or []})
        except (TypeError, ValueError):
            raise ValueError(f"Choose {label} from the list.") from None
        if any(item not in valid for item in chosen):
            raise ValueError(f"Choose {label} from the list.")
        return chosen

    closes_on = str(payload.get("closes_on") or "")[:10]
    if closes_on and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", closes_on):
        raise ValueError("Use a closing date like 2027-01-31.")
    return {
        "min_cgpa": _number(payload.get("min_cgpa"), "Minimum CGPA", 0, 10),
        "max_backlogs": _number(payload.get("max_backlogs"), "Active backlogs allowed", 0, 50, whole=True),
        "programme_ids": ids(payload.get("programme_ids"), programmes, "programmes"),
        "batch_ids": ids(payload.get("batch_ids"), batches, "batches"),
        "closes_on": closes_on,
    }


# ------------------------------------------------------------------ offers, outcomes and reports
def clean_offer(payload: dict[str, Any]) -> dict[str, Any]:
    company = campus_db.clean(payload.get("company"), 80)
    if not company:
        raise ValueError("Enter the company.")
    for key, label in (("offered_on", "Offer date"), ("joining_on", "Joining date")):
        value = str(payload.get(key) or "")[:10]
        if value and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError(f"{label}: use a date like 2027-01-31.")
    fixed = _number(payload.get("fixed_pay"), "Fixed pay", 0, 1_000_000_000)
    variable = _number(payload.get("variable_pay"), "Variable pay", 0, 1_000_000_000)
    accepted = str(payload.get("accepted") or "").lower() in {"1", "true", "yes", "on"}
    if accepted and not payload.get("joining_on"):
        raise ValueError("Add the joining date for an accepted offer.")
    return {"company": company, "role": campus_db.clean(payload.get("role"), 80), "offered_on": str(payload.get("offered_on") or "")[:10],
            "fixed_pay": fixed, "variable_pay": variable, "accepted": accepted, "joining_on": str(payload.get("joining_on") or "")[:10]}


def check_outcome(institution_id: int, email: str, outcome: str, offer_id: int) -> None:
    if outcome not in campus_db.OUTCOMES:
        raise ValueError("Choose placed, higher studies, own venture, still looking or opted out.")
    if outcome == "placed":
        chosen = campus_db.offer(institution_id, offer_id) if offer_id else None
        if not chosen or chosen["user_email"] != email:
            raise ValueError("Choose the offer the student accepted.")
        if not chosen["accepted"] or not chosen["joining_on"]:
            raise ValueError("The offer must be accepted, with a joining date, before the student counts as placed.")
        if chosen["status"] != "confirmed":
            raise ValueError("Confirm the offer first.")


def median(values: list[float]) -> float | None:
    """The middle salary of all accepted offers, lowest to highest (average of the two middle ones for an even count)."""
    clean = [float(value) for value in values if value is not None]
    return round(statistics.median(clean), 2) if clean else None


def season_figures(members: list[dict[str, Any]], outcomes: dict[str, dict], offers_by_id: dict[int, dict],
                   interviewed: set[str]) -> dict[str, Any]:
    """Placement %, higher studies %, medians and offer conversion for one group. Only confirmed records count."""
    graduating = len(members)
    placed, higher, fixed, total, with_offer = 0, 0, [], [], 0
    emails = {row["user_email"] for row in members}
    for email in emails:
        outcome = outcomes.get(email)
        if outcome and outcome.get("confirmed_at"):
            if outcome["outcome"] == "placed":
                chosen = offers_by_id.get(int(outcome.get("offer_id") or 0))
                if chosen and chosen["status"] == "confirmed" and chosen["accepted"] and chosen["joining_on"]:
                    placed += 1
                    if chosen.get("fixed_pay") is not None:
                        fixed.append(float(chosen["fixed_pay"]))
                        total.append(float(chosen["fixed_pay"]) + float(chosen.get("variable_pay") or 0))
            elif outcome["outcome"] == "higher_studies":
                higher += 1
    for email in emails:
        if any(item["user_email"] == email and item["status"] == "confirmed" for item in offers_by_id.values()):
            with_offer += 1
    interviewed_count = len(emails & interviewed)
    return {
        "graduating": graduating, "placed": placed, "higher_studies": higher,
        "placement_percent": round(100 * placed / graduating, 1) if graduating else None,
        "higher_studies_percent": round(100 * higher / graduating, 1) if graduating else None,
        "median_fixed": median(fixed), "median_total": median(total),
        "with_offer": with_offer, "interviewed": interviewed_count,
        "offer_conversion_percent": round(100 * with_offer / interviewed_count, 1) if interviewed_count else None,
    }


def nirf_marks(placed: int, higher: int, graduating: int) -> float | None:
    """NIRF 2024 management: placement and higher studies, out of 40."""
    return round(40 * (placed + higher) / graduating, 2) if graduating else None


def _interviewed(institution_id: int, emails: list[str]) -> set[str]:
    from .prep_db import outcomes as career_outcomes

    found = set()
    for email in emails:
        if any(item["kind"] in {"interview", "offer", "placed"} for item in career_outcomes(email)):
            found.add(email)
    found |= {item["user_email"] for item in campus_db.offers(institution_id)}
    return found


def summary(viewer: Viewer, now: float | None = None) -> dict[str, Any]:
    """The report: one row per programme and batch, then the total."""
    now = now or time.time()
    rows = student_rows(viewer, now)
    members = {row["user_email"]: row for row in scoped_members(viewer) if row["status"] == "active"}
    outcomes = campus_db.final_outcomes(viewer.institution_id)
    offers_by_id = {int(item["id"]): item for item in campus_db.offers(viewer.institution_id) if item["user_email"] in members}
    interviewed = _interviewed(viewer.institution_id, list(members))
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault((row["programme"] or "Programme not set", row["batch"] or "Batch not set"), []).append(row)

    def line(label_programme: str, label_batch: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        scores = [item["score"] for item in items if item["score"] is not None]
        figures = season_figures([members[item["email"]] for item in items], outcomes, offers_by_id, interviewed)
        return {"programme": label_programme, "batch": label_batch, "students": len(items),
                "levels": {level: sum(1 for item in items if item["level"] == level) for level in readiness.LEVELS},
                "average_score": round(sum(scores) / len(scores)) if scores else None,
                "active_7": sum(1 for item in items if item["days_inactive"] is not None and item["days_inactive"] < ACTIVE_DAYS),
                "follow_up": sum(1 for item in items if item["follow_up"]), **figures}

    lines = [line(programme, batch, items) for (programme, batch), items in sorted(groups.items())]
    record = campus_db.institution(viewer.institution_id) or {}
    programmes = {int(row["id"]): row for row in campus_db.programmes(viewer.institution_id, include_inactive=True)}
    years = []
    for item in campus_db.yearly_totals(viewer.institution_id):
        if viewer.role == "director" and int(item["programme_id"]) not in {viewer.programme_id}:
            continue
        years.append({**item, "programme": campus_db.programme_label(programmes.get(int(item["programme_id"]))) or "All programmes",
                      "placement_percent": round(100 * item["placed"] / item["graduating"], 1) if item["graduating"] else None,
                      "higher_studies_percent": round(100 * item["higher_studies"] / item["graduating"], 1) if item["graduating"] else None,
                      "nirf_marks": nirf_marks(item["placed"], item["higher_studies"], item["graduating"]), "saved_at": iso(item["saved_at"])})
    return {"lines": lines, "total": line("All programmes", "All batches", rows), "years": years,
            "salary_basis": record.get("salary_basis") or "total", "updated_at": iso(campus_db.last_computed(viewer.institution_id)),
            "generated_at": iso(now)}


def close_season(viewer: Viewer, year: int, by: str) -> list[dict[str, Any]]:
    """Save the year's totals without names, by programme and overall, so later reports survive account deletion."""
    batches = {int(row["id"]): row for row in campus_db.batches(viewer.institution_id, include_inactive=True)}
    graduating = [row for row in consenting(viewer.institution_id) if int(batches.get(int(row.get("batch_id") or 0), {}).get("end_year") or 0) == int(year)]
    if not graduating:
        raise ValueError(f"No sharing students in a batch ending in {year}.")
    outcomes = campus_db.final_outcomes(viewer.institution_id)
    offers_by_id = {int(item["id"]): item for item in campus_db.offers(viewer.institution_id)}
    saved = []
    by_programme: dict[int, list[dict[str, Any]]] = {}
    for row in graduating:
        by_programme.setdefault(int(row.get("programme_id") or 0), []).append(row)
    for programme_id, items in [*by_programme.items(), (0, graduating)]:
        figures = season_figures(items, outcomes, offers_by_id, set())
        campus_db.save_yearly_total(viewer.institution_id, programme_id, year, figures, source="season", by=by)
        saved.append({"programme_id": programme_id, **figures})
    return saved


def parse_yearly_upload(institution_id: int, text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Earlier years from a spreadsheet saved as CSV: year, programme, graduating, placed, higher studies, median salary."""
    reader = list(csv.reader(io.StringIO(text.strip())))
    if len(reader) < 2:
        return [], ["Add a header row and at least one year."]
    head = [cell.strip().lower().replace(" ", "_") for cell in reader[0]]
    need = ("year", "graduating", "placed", "higher_studies")
    if any(name not in head for name in need):
        return [], ["Columns: year, programme, specialisation, graduating, placed, higher_studies, median_fixed, median_total."]
    programmes = campus_db.programmes(institution_id, include_inactive=True)
    out, errors = [], []
    for number, cells in enumerate(reader[1:], start=2):
        item = {head[i]: cells[i].strip() for i in range(min(len(head), len(cells)))}
        try:
            year = _number(item.get("year"), "Year", 2000, 2100, whole=True)
            graduating = _number(item.get("graduating"), "Graduating", 0, 100000, whole=True)
            placed = _number(item.get("placed"), "Placed", 0, 100000, whole=True)
            higher = _number(item.get("higher_studies"), "Higher studies", 0, 100000, whole=True)
            if year is None or graduating is None or placed is None or higher is None:
                raise ValueError("year, graduating, placed and higher studies are needed")
            if placed + higher > graduating:
                raise ValueError("placed plus higher studies is more than graduating")
            programme_id = 0
            if item.get("programme"):
                spec = (item.get("specialisation") or "").lower()
                match = next((row for row in programmes if row["name"].lower() == item["programme"].lower()
                              and (row["specialisation"] or "").lower() == spec), None)
                if not match:
                    raise ValueError(f"programme '{item['programme']} {item.get('specialisation', '')}'.strip() is not in your list")
                programme_id = int(match["id"])
            out.append({"year": year, "programme_id": programme_id, "graduating": graduating, "placed": placed, "higher_studies": higher,
                        "median_fixed": _number(item.get("median_fixed"), "Median fixed", 0, 1_000_000_000),
                        "median_total": _number(item.get("median_total") or item.get("median_salary"), "Median total", 0, 1_000_000_000)})
        except ValueError as exc:
            errors.append(f"Row {number}: {str(exc).rstrip('.')}.")
    return ([] if errors else out), errors
