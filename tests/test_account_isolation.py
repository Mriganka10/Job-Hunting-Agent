"""Pages stay tied to the account they were opened for, and are never cached."""
import uuid

from tests.test_web import authenticated_client


def test_request_from_a_page_opened_for_another_account_is_refused():
    client = authenticated_client(f"second.{uuid.uuid4().hex[:8]}@example.com")
    response = client.get("/api/dashboard", headers={"X-JHA-Account": "first.user@example.com"})
    assert response.status_code == 409
    assert response.headers["X-JHA-Account-Changed"] == "1"
    # The same page for the signed-in account works, whatever the letter case.
    own = client.get("/api/account/name").json()["email"]
    assert client.get("/api/dashboard", headers={"X-JHA-Account": own.upper()}).status_code == 200
    # Writes are refused too, so one person's form never lands in another's account.
    refused = client.post("/api/account/name", json={"name": "First User"}, headers={"X-JHA-Account": "first.user@example.com"})
    assert refused.status_code == 409
    assert client.get("/api/account/name").json()["account_name"] == ""


def test_signed_in_pages_and_data_are_not_stored_by_browsers_or_proxies():
    client = authenticated_client("cache.user@example.com")
    for path in ("/", "/api/dashboard", "/privacy"):
        response = client.get(path)
        assert response.headers["Cache-Control"] == "no-store", path
        assert "Cookie" in response.headers["Vary"], path
    # Shared, non-personal catalogs keep their own caching.
    assert "max-age" in client.get("/api/roles").headers["Cache-Control"]


def test_pages_name_their_account_and_load_the_guard():
    client = authenticated_client("guard.user@example.com")
    page = client.get("/").text
    assert 'data-jha-account="guard.user@example.com"' in page and "account_guard.js" in page
    studio = client.get("/mock-test").text
    assert 'data-jha-account="guard.user@example.com"' in studio and "account_guard.js" in studio


def test_sidebar_offers_to_add_a_missing_name_and_shows_it_once_saved():
    client = authenticated_client(f"sidebar.{uuid.uuid4().hex[:8]}@example.com")
    page = client.get("/").text
    assert 'id="sidebar-add-name"' in page and 'id="greeting-add-name"' in page
    assert "Shown on your dashboard" not in page
    client.post("/api/account/name", json={"name": "Meera Iyer"})
    page = client.get("/").text
    assert '<b class="user-name" id="sidebar-name">Meera Iyer</b>' in page and 'id="sidebar-add-name"' not in page

def test_a_new_account_sees_none_of_another_accounts_data_and_the_owner_keeps_it():
    """User A has a profile, a run with job leads, a mock test and an interview.
    User B, signed in on the same server, sees a blank profile and cannot open
    any of A's records; A still sees everything afterwards."""
    from job_hunting_agent import db

    a_email = f"owner.{uuid.uuid4().hex[:8]}@example.com"
    a = authenticated_client(a_email)
    db.save_user_profile(a_email, {"profile": {"name": "Asha Owner", "email": a_email, "phone": "+91 90000 11111",
                                               "skills": ["Python"], "target_roles": ["Data Analyst"]}},
                         resume_name="asha.pdf")
    run_id = db.record_run(a_email, {"generated_at": "2026-12-28T10:00:00+05:30", "ats_report": {"score": 77},
                                     "jobs": [{"title": "Data Analyst", "company": "Acme", "url": "https://example.org/1",
                                               "portal": "linkedin", "match_score": 80}], "applications": []})
    test_id = db.create_mock_test(a_email, run_id=run_id, job_id="j1", job_title="Data Analyst", company="Acme",
                                  length="quick", difficulty="mixed", topics=["SQL"],
                                  questions=[{"id": "q1", "number": 1, "topic": "sql", "topic_label": "SQL", "difficulty": "easy",
                                              "question": "Pick one", "options": ["a", "b"], "source": "bank", "answer": 0}],
                                  time_limit_seconds=600)
    session_id = db.create_mock_interview_session(a_email, region="india", accent="en-IN", roles=("Data Analyst",),
                                                  skills=("SQL",), questions=[{"question": "Tell me about yourself"}])

    b = authenticated_client(f"newcomer.{uuid.uuid4().hex[:8]}@example.com")
    page = b.get("/").text
    assert "Asha Owner" not in page and "+91 90000 11111" not in page and "asha.pdf" not in page
    dashboard = b.get("/api/dashboard").json()
    assert not dashboard.get("latest_run") and dashboard["profile"]["name"] == ""
    for path in (f"/api/runs/{run_id}", f"/api/runs/{run_id}/jobs", f"/api/runs/{run_id}/resume-status",
                 f"/api/runs/{run_id}/improved-resume", f"/api/mock-test/{test_id}"):
        assert b.get(path).status_code == 404, path
    assert b.post(f"/api/mock-interview/{session_id}/rating", json={"rating": 5}).status_code == 404
    assert b.get("/api/mock-test/history").json() in ({"tests": []}, {"history": []}, []) or "Acme" not in b.get("/api/mock-test/history").text
    assert "Acme" not in b.get("/api/mock-interview/history").text
    assert "Acme" not in b.get("/api/progress/report").text and "Asha" not in b.get("/api/account/export").text

    # The owner's data is still there.
    assert a.get(f"/api/runs/{run_id}").status_code == 200
    assert a.get(f"/api/mock-test/{test_id}").status_code == 200
    assert "Asha Owner" in a.get("/").text


def test_profile_form_does_not_offer_earlier_entries_and_sign_out_clears_the_browser():
    client = authenticated_client(f"form.{uuid.uuid4().hex[:8]}@example.com")
    page = client.get("/").text
    form = page[page.index('<form id="agent-form"'):page.index("</form>", page.index('<form id="agent-form"'))]
    assert 'autocomplete="off"' in form.split(">", 1)[0]
    for field in ('id="name"', 'id="phone"', 'id="email"', 'id="linkedin_profile_url"', 'id="skills"'):
        tag = form[form.index(field) - 200:form.index(field) + 300]
        assert 'autocomplete="off"' in tag, field
    response = client.post("/api/auth/logout", follow_redirects=False)
    assert response.headers["Clear-Site-Data"] == '"cache", "storage"'
