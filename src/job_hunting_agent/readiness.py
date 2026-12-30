"""Career Readiness Index: one score out of 100 from four parts.

    R  resume       latest ATS score of the student's own resume
    T  tests        average of the last three qualifying mock tests
    I  interviews   average of the last three qualifying mock interviews
    P  consistency  share of the last four weeks with a completed test or interview

Score = weights . (R, T, I, P), rounded to a whole number before the level is set.
Weights and cut-offs are Kairoz's defaults unless a college sets its own.

Only score columns are read here (never answers or stored run results), so
reports over hundreds of students stay quick and private.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from typing import Any

from . import db
from .ops_db import _all, _q

PARTS = ("resume", "tests", "interviews", "consistency")
PART_NAMES = {"resume": "Resume", "tests": "Mock tests", "interviews": "Mock interviews", "consistency": "Practice consistency"}
DEFAULT_WEIGHTS = {"resume": 25, "tests": 30, "interviews": 30, "consistency": 15}
DEFAULT_CUTOFFS = {"ready": 75, "part": 60, "improving": 50}
LEVELS = ("job_ready", "improving", "needs_attention", "not_assessed")
LEVEL_NAMES = {"job_ready": "Job Ready", "improving": "Improving", "needs_attention": "Needs Attention",
               "not_assessed": "Not Yet Assessed"}
QUALIFYING_TEST_QUESTIONS = 20
QUALIFYING_TEST_DIFFICULTY = "mixed"
QUALIFYING_INTERVIEW_QUESTIONS = 8
RECENT = 3                  # tests and interviews averaged
WEEKS = 4                   # consistency window
WEEK = 7 * 24 * 3600
NEXT_STEPS = {
    "resume": ("Improve your resume", "/#resume"),
    "tests": ("Take a mock test", "/mock-test"),
    "interviews": ("Practise a mock interview", "/mock-interview"),
    "consistency": ("Practise once every week", "/mock-test"),
}


def default_settings() -> dict[str, Any]:
    return {"version": 0, "weights": dict(DEFAULT_WEIGHTS), "cutoffs": dict(DEFAULT_CUTOFFS)}


def validate_settings(weights: dict[str, Any], cutoffs: dict[str, Any]) -> tuple[dict[str, int], dict[str, int]]:
    try:
        clean_weights = {part: round(float(weights.get(part))) for part in PARTS}
        clean_cutoffs = {key: round(float(cutoffs.get(key))) for key in DEFAULT_CUTOFFS}
    except (TypeError, ValueError):
        raise ValueError("Weights and cut-offs must be whole numbers.") from None
    if any(not 0 <= value <= 100 for value in clean_weights.values()):
        raise ValueError("Each weight must be from 0 to 100.")
    if sum(clean_weights.values()) != 100:
        raise ValueError(f"The four weights must add up to 100 (now {sum(clean_weights.values())}).")
    if any(not 1 <= value <= 100 for value in clean_cutoffs.values()):
        raise ValueError("Cut-offs must be from 1 to 100.")
    if clean_cutoffs["improving"] >= clean_cutoffs["ready"]:
        raise ValueError("The Improving cut-off must be below the Job Ready cut-off.")
    return clean_weights, clean_cutoffs


def ts(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=UTC)).timestamp()
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).timestamp()


# ------------------------------------------------------------------ the calculation itself
def score(resume: float | None, tests: list[float], interviews: list[float], active_weeks: int,
          settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """tests and interviews: qualifying scores, newest first. active_weeks: 0 to 4."""
    settings = settings or default_settings()
    weights, cutoffs = settings["weights"], settings["cutoffs"]
    recent_tests, recent_interviews = tests[:RECENT], interviews[:RECENT]
    parts: dict[str, float | None] = {
        "resume": float(resume) if resume is not None else None,
        "tests": round(sum(recent_tests) / len(recent_tests), 2) if recent_tests else None,
        "interviews": round(sum(recent_interviews) / len(recent_interviews), 2) if recent_interviews else None,
        "consistency": round(100 * max(0, min(WEEKS, int(active_weeks))) / WEEKS, 2),
    }
    missing = []
    if parts["resume"] is None:
        missing.append("resume")
    if len(tests) < 2:
        missing.append("tests")
    if not interviews:
        missing.append("interviews")
    exact = None if missing else sum(weights[part] * float(parts[part]) for part in PARTS) / 100
    total = None if exact is None else int(_round_half_up(exact))
    if total is None:
        level = "not_assessed"
    elif total >= cutoffs["ready"] and all(float(parts[part]) >= cutoffs["part"] for part in ("resume", "tests", "interviews")):
        level = "job_ready"
    elif total >= cutoffs["improving"]:
        level = "improving"
    else:
        level = "needs_attention"
    known = {part: value for part, value in parts.items() if value is not None}
    weakest = (missing[0] if missing else min(known, key=lambda part: (known[part], PARTS.index(part)))) if known or missing else "resume"
    label, href = NEXT_STEPS[weakest]
    return {
        "parts": {part: (None if value is None else round(value, 1)) for part, value in parts.items()},
        "exact": None if exact is None else round(exact, 2),
        "total": total,
        "level": level,
        "level_name": LEVEL_NAMES[level],
        "weakest": weakest,
        "weakest_name": PART_NAMES[weakest],
        "next_step": {"label": label, "href": href},
        "missing": missing,
        "qualifying": {"tests": len(tests), "interviews": len(interviews)},
        "settings_version": int(settings.get("version") or 0),
    }


def _round_half_up(value: float) -> int:
    return int(value + 0.5 + 1e-9)


def missing_text(missing: list[str]) -> list[str]:
    texts = {
        "resume": "Run the agent once with your own resume to get a resume score.",
        "tests": f"Complete two mock tests with {QUALIFYING_TEST_QUESTIONS} or more questions at mixed difficulty.",
        "interviews": f"Complete one mock interview with {QUALIFYING_INTERVIEW_QUESTIONS} or more questions.",
    }
    return [texts[item] for item in missing if item in texts]


# ------------------------------------------------------------------ reading the score columns
def _chunks(items: list[str], size: int = 400):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def _marks(items: list[str]) -> str:
    return ",".join("?" for _ in items)


def _mark_old_runs(conn: Any, emails: list[str]) -> None:
    """Runs recorded before own_resume existed: own when the run's name and email match the account."""
    from .own_resume import account_display_name, same_name

    rows = _all(conn, f"SELECT id, user_email, profile_summary FROM run_records WHERE own_resume IS NULL AND user_email IN ({_marks(emails)})",
                tuple(emails))
    for row in rows:
        try:
            summary = row["profile_summary"] if isinstance(row["profile_summary"], dict) else json.loads(row["profile_summary"] or "{}")
        except (TypeError, ValueError):
            summary = {}
        email_ok = db.normalize_email(str(summary.get("email") or "")) == row["user_email"]
        expected = account_display_name(row["user_email"])
        name_ok = not expected or not summary.get("name") or same_name(str(summary.get("name")), expected)
        _q(conn, "UPDATE run_records SET own_resume = ? WHERE id = ?", (1 if email_ok and name_ok else 0, row["id"]))


def _count_interview_questions(conn: Any, emails: list[str]) -> None:
    rows = _all(conn, f"SELECT id, questions FROM mock_interview_records WHERE status = 'completed' AND question_count IS NULL "
                      f"AND user_email IN ({_marks(emails)})", tuple(emails))
    for row in rows:
        try:
            groups = row["questions"] if isinstance(row["questions"], list) else json.loads(row["questions"] or "[]")
            count = sum(len(group.get("questions") or []) if isinstance(group, dict) else 1 for group in groups)
        except (TypeError, ValueError, AttributeError):
            count = 0
        _q(conn, "UPDATE mock_interview_records SET question_count = ? WHERE id = ?", (int(count), row["id"]))


def inputs(emails: list[str], now: float | None = None) -> dict[str, dict[str, Any]]:
    """Per student: own resume score, qualifying test and interview scores (newest first), active weeks, last activity."""
    now = now or time.time()
    emails = sorted({db.normalize_email(email) for email in emails if email})
    out = {email: {"resume": None, "tests": [], "interviews": [], "weeks": set(), "last_active": None} for email in emails}

    def seen(email: str, when: float | None) -> None:
        if when is None:
            return
        item = out[email]
        item["last_active"] = max(item["last_active"] or 0, when)
        age = now - when
        if 0 <= age < WEEKS * WEEK:
            item["weeks"].add(int(age // WEEK))

    with db.connection() as conn:
        for chunk in _chunks(emails):
            _mark_old_runs(conn, chunk)
            _count_interview_questions(conn, chunk)
            for row in _all(conn, f"SELECT user_email, ats_score, created_at FROM run_records WHERE own_resume = 1 AND user_email IN ({_marks(chunk)}) "
                                  "ORDER BY id DESC", tuple(chunk)):
                item = out[row["user_email"]]
                if item["resume"] is None:
                    item["resume"] = float(row["ats_score"] or 0)
                when = ts(row["created_at"])
                if when:
                    item["last_active"] = max(item["last_active"] or 0, when)
            for row in _all(conn, f"SELECT user_email, score_percent, total, difficulty, completed_at FROM mock_test_records "
                                  f"WHERE status = 'completed' AND user_email IN ({_marks(chunk)}) ORDER BY id DESC", tuple(chunk)):
                when = ts(row["completed_at"])
                seen(row["user_email"], when)
                if int(row["total"] or 0) >= QUALIFYING_TEST_QUESTIONS and str(row["difficulty"] or "") == QUALIFYING_TEST_DIFFICULTY:
                    out[row["user_email"]]["tests"].append((when or 0, float(row["score_percent"] or 0)))
            for row in _all(conn, f"SELECT user_email, score, question_count, completed_at FROM mock_interview_records "
                                  f"WHERE status = 'completed' AND user_email IN ({_marks(chunk)}) ORDER BY id DESC", tuple(chunk)):
                when = ts(row["completed_at"])
                seen(row["user_email"], when)
                if int(row["question_count"] or 0) >= QUALIFYING_INTERVIEW_QUESTIONS:
                    out[row["user_email"]]["interviews"].append((when or 0, float(row["score"] or 0)))
            for row in _all(conn, f"SELECT email, last_login_at FROM users WHERE email IN ({_marks(chunk)})", tuple(chunk)):
                when = ts(row["last_login_at"])
                if when:
                    out[row["email"]]["last_active"] = max(out[row["email"]]["last_active"] or 0, when)
    for item in out.values():
        item["tests"] = [value for _, value in sorted(item["tests"], key=lambda pair: -pair[0])]
        item["interviews"] = [value for _, value in sorted(item["interviews"], key=lambda pair: -pair[0])]
        item["active_weeks"] = len(item.pop("weeks"))
    return out


def for_students(emails: list[str], settings: dict[str, Any] | None = None, now: float | None = None) -> dict[str, dict[str, Any]]:
    now = now or time.time()
    result = {}
    for email, item in inputs(emails, now).items():
        value = score(item["resume"], item["tests"], item["interviews"], item["active_weeks"], settings)
        value["last_active"] = item["last_active"]
        value["days_inactive"] = int((now - item["last_active"]) // 86400) if item["last_active"] else None
        result[email] = value
    return result


def for_student(email: str, settings: dict[str, Any] | None = None, now: float | None = None) -> dict[str, Any]:
    return for_students([email], settings, now)[db.normalize_email(email)]
