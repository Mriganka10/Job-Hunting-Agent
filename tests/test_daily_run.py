"""Daily Run says what it does and what is new since the previous run."""
import uuid

from job_hunting_agent import db, web


def test_new_leads_are_counted_against_the_previous_run():
    email = f"daily.{uuid.uuid4().hex[:8]}@example.com"
    first = [{"url": "https://example.org/1", "portal": "linkedin", "match_score": 80},
             {"url": "https://example.org/2", "portal": "linkedin", "match_score": 50}]
    assert web._new_since_last_run(email, first) == {"jobs": 2, "strong": 1, "compared_with": ""}
    db.record_run(email, {"generated_at": "2026-12-27T09:00:00", "ats_report": {"score": 70}, "jobs": first, "applications": []})
    same = web._new_since_last_run(email, first)
    assert same["jobs"] == 0 and same["strong"] == 0 and same["compared_with"]
    later = web._new_since_last_run(email, [*first, {"url": "https://example.org/3", "portal": "naukri", "match_score": 75}])
    assert later["jobs"] == 1 and later["strong"] == 1


def test_run_page_explains_daily_run():
    from tests.test_web import authenticated_client

    page = authenticated_client(f"daily.{uuid.uuid4().hex[:8]}@example.com").get("/").text
    assert "Repeats this search every day at the time you choose and shows only what is new." in page
