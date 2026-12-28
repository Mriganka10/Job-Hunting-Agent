"""The student's own progress summary: profile completion, starting vs latest
scores, applications and offers, and the skills to work on next.

Starting scores come from prep_db.baseline_scores (saved the first time each
score exists). For students who practised before baselines were saved, the
earliest stored record is used once and then saved as the baseline.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from . import db, prep_db

COMPLETION_ITEMS = (
    ("name", "Name"), ("email", "Email"), ("phone", "Phone"), ("resume_name", "Resume"),
    ("target_roles", "Target roles"), ("job_area", "Job area"), ("locations", "Locations"),
    ("skills", "Skills"), ("linkedin_profile_url", "LinkedIn profile"),
)


def _iso(ts: float | None) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat() if ts else ""


def _parse_ts(value: Any) -> float | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def completion(profile: dict[str, Any]) -> dict[str, Any]:
    done, missing = [], []
    for key, label in COMPLETION_ITEMS:
        (done if str(profile.get(key) or "").strip() else missing).append(label)
    return {"percent": round(100 * len(done) / len(COMPLETION_ITEMS)), "done": done, "missing": missing}


def _score_pair(user_email: str, metric: str, records: list[dict[str, Any]], value_key: str, time_key: str) -> dict[str, Any]:
    """First (baseline) and latest score of one kind. Records are newest first."""
    stored = prep_db.baselines(user_email).get(metric)
    if not stored and records:
        earliest = records[-1]
        ts = _parse_ts(earliest.get(time_key))
        prep_db.record_baseline(user_email, metric, float(earliest.get(value_key) or 0), "earliest record", ts=ts)
        stored = prep_db.baselines(user_email).get(metric)
    latest = records[0] if records else None
    first = round(stored["value"], 1) if stored else None
    current = round(float(latest.get(value_key) or 0), 1) if latest else None
    return {
        "first": first,
        "first_at": _iso(stored["ts"]) if stored else "",
        "latest": current,
        "latest_at": str(latest.get(time_key) or "") if latest else "",
        "change": round(current - first, 1) if first is not None and current is not None and len(records) > 1 else None,
        "count": len(records),
    }


def outcome_summary(user_email: str) -> dict[str, Any]:
    items = prep_db.outcomes(user_email)
    counts = {kind: {"total": 0, "confirmed": 0} for kind in prep_db.OUTCOME_KINDS}
    for item in items:
        bucket = counts.get(item["kind"])
        if bucket is not None:
            bucket["total"] += 1
            bucket["confirmed"] += int(item.get("status") == "confirmed")
    return {"counts": counts, "items": [{**item, "ts": _iso(item.get("ts"))} for item in items[:50]]}


def build_summary(user_email: str, profile: dict[str, Any]) -> dict[str, Any]:
    runs = db.latest_runs(user_email, limit=200)
    tests = [item for item in db.latest_mock_tests(user_email, limit=500) if item.get("status") == "completed"]
    interviews = [item for item in db.latest_mock_interviews(user_email, limit=500) if item.get("status") == "completed"]
    resume = _score_pair(user_email, "resume_score", runs, "ats_score", "generated_at")
    test = _score_pair(user_email, "mock_test", tests, "percent", "completed_at")
    interview = _score_pair(user_email, "mock_interview", interviews, "score", "completed_at")
    latest_payload = (runs[0].get("payload") or {}) if runs else {}
    resume_gaps = list((latest_payload.get("ats_report") or {}).get("missing_keywords") or [])[:6]
    jd_gaps: list[str] = []
    for record in prep_db.job_descriptions(user_email, limit=5):
        for skill in (record.get("analysis") or {}).get("missing") or []:
            if skill not in jd_gaps and skill not in resume_gaps:
                jd_gaps.append(skill)
    return {
        "completion": completion(profile),
        "resume_score": resume,
        "mock_test": test,
        "mock_interview": interview,
        "outcomes": outcome_summary(user_email),
        "skills_to_improve": {"from_resume_check": resume_gaps, "from_job_descriptions": jd_gaps[:6]},
    }


def light_summary(user_email: str, profile: dict[str, Any]) -> dict[str, Any]:
    """The same scores as build_summary, reading only the latest records (for reports over many students).

    A full history is read only once for a score that has no saved starting value yet.
    """
    stored = prep_db.baselines(user_email)
    runs = db.latest_runs(user_email, limit=2)
    tests = db.latest_mock_tests(user_email, limit=2)
    interviews = [item for item in db.latest_mock_interviews(user_email, limit=10) if item.get("status") == "completed"][:2]
    if "resume_score" not in stored and runs:
        runs = db.latest_runs(user_email, limit=200)
    if "mock_test" not in stored and tests:
        tests = db.latest_mock_tests(user_email, limit=500)
    if "mock_interview" not in stored and interviews:
        interviews = [item for item in db.latest_mock_interviews(user_email, limit=500) if item.get("status") == "completed"]
    latest_payload = (runs[0].get("payload") or {}) if runs else {}
    resume_gaps = list((latest_payload.get("ats_report") or {}).get("missing_keywords") or [])[:6]
    return {
        "completion": completion(profile),
        "resume_score": _score_pair(user_email, "resume_score", runs, "ats_score", "generated_at"),
        "mock_test": _score_pair(user_email, "mock_test", tests, "percent", "completed_at"),
        "mock_interview": _score_pair(user_email, "mock_interview", interviews, "score", "completed_at"),
        "outcomes": outcome_summary(user_email),
        "resume_gaps": resume_gaps,
    }


def readiness(resume: float | None, test: float | None, interview: float | None) -> dict[str, Any]:
    """One readiness number: the average of the latest resume, mock test and interview scores the student has.

    Ready needs an average of 70+ from at least two of the three; 50 to 69 is Almost ready.
    """
    scores = [float(value) for value in (resume, test, interview) if value is not None]
    if not scores:
        return {"score": None, "label": "Not started"}
    value = round(sum(scores) / len(scores))
    if value >= 70 and len(scores) >= 2:
        label = "Ready"
    elif value >= 50:
        label = "Almost ready"
    else:
        label = "Needs support"
    return {"score": value, "label": label}
