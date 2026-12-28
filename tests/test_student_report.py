"""The student report: completion, first vs latest scores, outcomes, skills to improve."""
import uuid

from job_hunting_agent import db, prep_db
from tests.test_web import authenticated_client


def _client():
    email = f"report.{uuid.uuid4().hex[:8]}@example.com"
    return email, authenticated_client(email)


def test_starting_scores_are_kept_and_compared_with_the_latest():
    email, client = _client()
    db.record_run(email, {"generated_at": "2026-12-01T10:00:00", "ats_report": {"score": 58, "missing_keywords": ["Tableau"]},
                          "jobs": [], "applications": []})
    assert prep_db.record_baseline(email, "resume_score", 58, "first run")
    assert not prep_db.record_baseline(email, "resume_score", 90, "later")  # the first stays
    db.record_run(email, {"generated_at": "2026-12-20T10:00:00", "ats_report": {"score": 74, "missing_keywords": ["Tableau", "SQL"]},
                          "jobs": [], "applications": []})
    summary = client.get("/api/progress/summary").json()
    assert summary["resume_score"]["first"] == 58 and summary["resume_score"]["latest"] == 74 and summary["resume_score"]["change"] == 16
    assert summary["mock_test"]["latest"] is None
    assert "Tableau" in summary["skills_to_improve"]["from_resume_check"]
    assert summary["completion"]["percent"] < 100 and "Resume" in summary["completion"]["missing"]


def test_outcomes_are_entered_by_the_student_and_stay_unconfirmed():
    email, client = _client()
    assert client.post("/api/progress/outcomes", json={"kind": "offer", "company": ""}).status_code == 400
    assert client.post("/api/progress/outcomes", json={"kind": "bonus", "company": "Acme"}).status_code == 400
    result = client.post("/api/progress/outcomes", json={"kind": "offer", "company": "Deloitte", "role": "Business Analyst",
                                                         "happened_on": "2026-12-28"}).json()
    assert result["counts"]["offer"] == {"total": 1, "confirmed": 0}
    item = result["items"][0]
    assert item["status"] == "unconfirmed" and item["entered_by"] == "student"
    _, other = _client()
    assert other.get("/api/progress/summary").json()["outcomes"]["items"] == []
    assert other.delete(f"/api/progress/outcomes/{item['id']}").status_code == 404
    assert client.delete(f"/api/progress/outcomes/{item['id']}").json()["counts"]["offer"]["total"] == 0


def test_progress_page_shows_the_new_sections():
    _, client = _client()
    page = client.get("/progress").text
    assert 'id="journey"' in page and 'id="outcome-form"' in page and "Applications and offers" in page
