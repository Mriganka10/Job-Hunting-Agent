"""New search, Run history and the daily run's own profile."""
from uuid import uuid4

from job_hunting_agent import db, web
from job_hunting_agent.models import AtsReport
from tests.test_web import authenticated_client


class FakeAgent:
    """Finishes a run at once with one lead named after the candidate."""

    def __init__(self, config):
        self.config = config
        self.timings = {"search_health": "ok"}

    def run(self, resume_path, build_documents=True):
        name = self.config.profile.name
        job = {"portal": "linkedin", "title": f"Analyst for {name}", "company": "Acme", "url": f"https://x/{name}", "source_id": name}
        from job_hunting_agent.models import JobLead
        lead = JobLead(**{k: v for k, v in job.items()}, location="Kolkata")
        return AtsReport(score=70, strengths=(), improvements=(), missing_keywords=()), [lead], [], {"status": "preparing"}


def _form(name: str) -> dict:
    return {"name": name, "phone": "+91 98765 43210", "target_roles": "Data Analyst", "locations": "Kolkata",
            "skills": "SQL, Excel", "experience_years": "1", "application_mode": "draft", "consent": "true"}


def _run(client, name: str, resume: bytes | None = None):
    files = {"resume": (f"{name}.txt", resume or f"{name}\nSQL Excel data analyst".encode(), "text/plain")} if resume is not False else None
    return client.post("/api/run", data=_form(name), files=files)


def _setup(monkeypatch):
    monkeypatch.setattr(web, "JobHuntingAgent", FakeAgent)
    monkeypatch.setattr(web, "_submit_document_task", lambda *a, **k: None)
    email = f"hist-{uuid4().hex[:10]}@example.com"
    return email, authenticated_client(email)


def test_new_search_empties_the_form_and_workspace_and_keeps_history(monkeypatch):
    email, client = _setup(monkeypatch)
    assert _run(client, "Riya Sen").status_code == 200
    dash = client.get("/api/dashboard").json()
    assert dash["latest_run"]["payload"]["jobs"][0]["title"] == "Analyst for Riya Sen"
    assert dash["profile"]["name"] == "Riya Sen" and "_search_profile" not in dash["latest_run"]["payload"]

    assert client.post("/api/workspace/new").json() == {"status": "new"}
    dash = client.get("/api/dashboard").json()
    assert dash["latest_run"] is None and dash["workspace"] == "new" and dash["run_count"] == 1
    assert dash["profile"]["name"] == "" and dash["profile"]["resume_name"] == ""
    page = client.get("/").text
    assert 'value="Riya Sen"' not in page and "Saved resume" not in page
    # The sign-in email is not put back either: the next resume may be someone else's.
    assert dash["profile"]["email"] == "" and f'value="{email}"' not in page
    # Without a new resume the run is refused: nothing from the earlier person is reused.
    assert _run(client, "Arjun Das", resume=False).status_code == 400

    assert _run(client, "Arjun Das").status_code == 200
    dash = client.get("/api/dashboard").json()
    assert dash["latest_run"]["payload"]["jobs"][0]["title"] == "Analyst for Arjun Das"
    assert dash["shown_profile"]["name"] == "Arjun Das"

    history = client.get("/api/history").json()
    assert [item["profile"]["name"] for item in history["runs"]] == ["Arjun Das", "Riya Sen"]
    assert history["runs"][1]["profile"]["resume_name"] == "Riya Sen.txt" and history["runs"][1]["profile"]["can_reuse"]
    assert history["active_run_id"] == history["runs"][0]["run_id"]
    assert "Run history" in client.get("/history").text


def test_open_and_reuse_an_earlier_run(monkeypatch):
    email, client = _setup(monkeypatch)
    _run(client, "Riya Sen")
    _run(client, "Arjun Das")
    riya = client.get("/api/history").json()["runs"][1]["run_id"]

    assert client.post(f"/api/history/{riya}/open").status_code == 200
    dash = client.get("/api/dashboard").json()
    assert dash["latest_run"]["payload"]["jobs"][0]["title"] == "Analyst for Riya Sen"
    assert dash["profile"]["name"] == "Arjun Das"  # opening shows results; the form is unchanged

    assert client.post(f"/api/history/{riya}/reuse").status_code == 200
    profile = client.get("/api/dashboard").json()["profile"]
    assert profile["name"] == "Riya Sen" and profile["resume_name"].endswith("Riya Sen.txt")
    # Reused details run again without uploading the resume.
    assert _run(client, "Riya Sen", resume=False).status_code == 200
    # Another account cannot open or reuse these runs.
    other = authenticated_client(f"other-{uuid4().hex[:8]}@example.com")
    assert other.post(f"/api/history/{riya}/open").status_code == 404
    assert other.post(f"/api/history/{riya}/reuse").status_code == 404


def test_sign_out_starts_the_next_sign_in_fresh(monkeypatch):
    email, client = _setup(monkeypatch)
    _run(client, "Riya Sen")
    client.post("/api/auth/logout", follow_redirects=False)
    client = authenticated_client(email)
    dash = client.get("/api/dashboard").json()
    assert dash["profile"]["name"] == "" and dash["latest_run"] is None and dash["workspace"] == "new"
    assert len(client.get("/api/history").json()["runs"]) == 1


def test_daily_run_keeps_its_own_profile(monkeypatch):
    email, client = _setup(monkeypatch)
    scheduled = client.post("/api/scheduler/start", data={**_form("Riya Sen"), "daily_at": "07:30"},
                            files={"resume": ("Riya.txt", b"Riya Sen SQL Excel", "text/plain")})
    assert scheduled.status_code == 200
    client.post("/api/workspace/new")
    dash = client.get("/api/dashboard").json()
    # The form stays empty although the schedule has Riya's profile, and says whose profile it runs.
    assert dash["profile"]["name"] == "" and dash["scheduler"]["profile"]["name"] == "Riya Sen"

    _run(client, "Arjun Das")
    result = web.run_scheduled_user(email)
    assert result["jobs"][0]["title"] == "Analyst for Riya Sen"
    dash = client.get("/api/dashboard").json()
    # The daily run does not replace Arjun's results on screen; the dashboard points to it instead.
    assert dash["latest_run"]["payload"]["jobs"][0]["title"] == "Analyst for Arjun Das"
    assert dash["newer_daily_run"]["name"] == "Riya Sen" and dash["scheduler"]["last_result"] is None
    assert dash["profile"]["name"] == "Arjun Das"
    assert client.get("/api/history").json()["runs"][0]["trigger"] == "scheduled"


def test_older_accounts_still_see_their_latest_run():
    email = f"legacy-{uuid4().hex[:8]}@example.com"
    client = authenticated_client(email)
    run_id = db.record_run(email, {"generated_at": "2026-10-30T10:00:00", "jobs": [{"portal": "linkedin", "title": "Data Scientist"}],
                                   "ats_report": {"score": 60}, "_config_snapshot": {"profile": {"name": "Old Run"}}})
    assert db.active_run_id(email) is None
    dash = client.get("/api/dashboard").json()
    assert dash["latest_run"]["id"] == run_id and dash["workspace"] == "run"
    item = client.get("/api/history").json()["runs"][0]
    assert item["profile"]["name"] == "Old Run" and item["profile"]["can_reuse"] is False
    assert client.post(f"/api/history/{run_id}/reuse").status_code == 409
