"""Placement teams: Kairoz creates them, admins invite students, students choose to share,
and each institution sees only its own students who accepted."""
import io
import uuid
import zipfile

from job_hunting_agent import db, prep_db, web
from tests.test_web import authenticated_client

JD = ("Business Analyst - Consulting. Acme Advisory is hiring a Business Analyst in Kolkata. 0-2 years. "
      "Requirements: Excel, SQL, Power BI, market research and stakeholder management. You will build dashboards "
      "and prepare client reports for consulting projects.")


def _email(tag: str) -> str:
    return f"{tag}.{uuid.uuid4().hex[:8]}@example.com"


def _setup(monkeypatch):
    kairoz = _email("kairoz")
    monkeypatch.setenv("JOB_AGENT_ADMIN_EMAILS", kairoz)
    staff, student = _email("placement"), _email("student")
    kairoz_client = authenticated_client(kairoz)
    created = kairoz_client.post("/api/admin/institutions", json={"name": "Sister Nivedita University", "admins": staff})
    assert created.status_code == 200
    return kairoz_client, created.json()["id"], staff, authenticated_client(staff), student, authenticated_client(student)


def test_only_kairoz_admins_create_institutions(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_ADMIN_EMAILS", "")
    client = authenticated_client(_email("someone"))
    assert client.post("/api/admin/institutions", json={"name": "X College", "admins": "a@example.com"}).status_code == 403
    assert client.get("/institution").status_code == 403


def test_students_are_visible_only_after_they_accept_and_until_they_stop(monkeypatch):
    _, inst, staff, team, student, me = _setup(monkeypatch)
    invite = team.post(f"/api/institutions/{inst}/students",
                       data={"text": f"email,batch,course,specialisation\n{student}, MBA 2025-27, MBA, Marketing\nnot-an-email"})
    assert invite.status_code == 200
    assert invite.json()["invited"] == [student] and invite.json()["errors"][0]["line"] == "3"

    # Invited, not accepted: nothing is visible.
    assert team.get(f"/api/institutions/{inst}/report").json()["totals"]["students"] == 0
    assert team.get(f"/api/institutions/{inst}/student", params={"email": student}).status_code == 404

    membership = me.get("/api/institution/membership").json()
    assert membership["items"][0]["status"] == "invited" and membership["items"][0]["batch"] == "MBA 2025-27"
    assert any("Mock test" in line for line in membership["shared"]) and any("resume file" in line for line in membership["not_shared"])

    db.record_run(student, {"generated_at": "2026-12-01T10:00:00", "ats_report": {"score": 55, "missing_keywords": ["Power BI"]},
                            "jobs": [], "applications": []})
    assert me.post(f"/api/institution/membership/{inst}/respond", json={"accept": True}).json()["status"] == "active"
    report = team.get(f"/api/institutions/{inst}/report").json()
    assert report["totals"]["students"] == 1
    row = report["students"][0]
    assert row["email"] == student and row["batch"] == "MBA 2025-27" and row["resume_score"]["latest"] == 55
    assert report["groups"][0]["name"] == "MBA 2025-27"
    assert {"skill": "Power BI", "students": 1} in report["groups"][0]["skill_gaps"]
    assert "resume_text" not in str(row) and "answers" not in row

    # Another institution's team cannot see this one.
    _, other, _, other_team, _, _ = _setup(monkeypatch)
    assert other_team.get(f"/api/institutions/{inst}/report").status_code == 403
    assert other_team.get(f"/api/institutions/{other}/report").json()["totals"]["students"] == 0
    # A student shares with one institution at a time.
    other_team.post(f"/api/institutions/{other}/students", data={"text": student})
    assert me.post(f"/api/institution/membership/{other}/respond", json={"accept": True}).status_code == 409

    assert me.post(f"/api/institution/membership/{inst}/leave").status_code == 200
    assert team.get(f"/api/institutions/{inst}/report").json()["totals"]["students"] == 0


def test_shared_job_description_reaches_students_and_company_readiness(monkeypatch):
    _, inst, _, team, student, me = _setup(monkeypatch)
    team.post(f"/api/institutions/{inst}/students", data={"text": f"{student}, Batch A"})
    me.post(f"/api/institution/membership/{inst}/respond", json={"accept": True})
    shared = team.post(f"/api/institutions/{inst}/jds", data={"text": JD, "company": "Acme Advisory", "title": "Business Analyst",
                                                              "batches": '["Batch A"]'})
    assert shared.status_code == 200 and shared.json()["students"] == 1
    items = me.get("/api/job-descriptions").json()["items"]
    assert items[0]["company"] == "Acme Advisory" and items[0]["shared_by"] == "Sister Nivedita University"
    assert items[0]["questions"] and items[0]["analysis"]["missing"]
    company = team.get(f"/api/institutions/{inst}/report").json()["companies"][0]
    assert company["shared_with"] == 1 and company["batches"] == ["Batch A"]
    assert team.get(f"/api/institutions/{inst}/jds").json()["items"][0]["shared_with"] == 1

    # A student who joins later gets the job descriptions already shared with their batch.
    late, late_client = _email("late"), None
    team.post(f"/api/institutions/{inst}/students", data={"text": f"{late}, Batch A"})
    late_client = authenticated_client(late)
    late_client.post(f"/api/institution/membership/{inst}/respond", json={"accept": True})
    assert late_client.get("/api/job-descriptions").json()["items"][0]["title"] == "Business Analyst"


def test_placement_team_confirms_offers_and_students_cannot_remove_confirmed(monkeypatch):
    _, inst, _, team, student, me = _setup(monkeypatch)
    team.post(f"/api/institutions/{inst}/students", data={"text": student})
    me.post(f"/api/institution/membership/{inst}/respond", json={"accept": True})
    item = me.post("/api/progress/outcomes", json={"kind": "offer", "company": "Deloitte"}).json()["items"][0]
    assert team.post(f"/api/institutions/{inst}/outcomes/{item['id']}/status", json={"email": student, "status": "confirmed"}).status_code == 200
    assert me.delete(f"/api/progress/outcomes/{item['id']}").status_code == 404  # confirmed: the team's record now
    team.post(f"/api/institutions/{inst}/outcomes", json={"email": student, "kind": "placed", "company": "Deloitte"})
    totals = team.get(f"/api/institutions/{inst}/report").json()["totals"]["outcomes"]
    assert totals["offer"] == {"total": 1, "confirmed": 1} and totals["placed"] == {"total": 1, "confirmed": 1}
    entries = me.get("/api/progress/summary").json()["outcomes"]["items"]
    assert {entry["entered_by"] for entry in entries} == {"student", "placement"}


def test_reminders_for_inactive_students_and_downloads(monkeypatch):
    _, inst, _, team, student, me = _setup(monkeypatch)
    team.post(f"/api/institutions/{inst}/students", data={"text": f"{student}, Batch B, BBA"})
    me.post(f"/api/institution/membership/{inst}/respond", json={"accept": True})
    report = team.get(f"/api/institutions/{inst}/report", params={"inactive_days": 1}).json()
    assert report["inactive"] == []  # signed in just now
    first = team.post(f"/api/institutions/{inst}/reminders", json={"emails": [student, "stranger@example.com"], "message": "Take a mock test this week."}).json()
    assert first["sent"] == 1
    assert team.post(f"/api/institutions/{inst}/reminders", json={"emails": [student]}).json()["skipped_recent"] == [student]
    assert me.get("/api/institution/membership").json()["reminder"]["message"] == "Take a mock test this week."

    xlsx = team.get(f"/api/institutions/{inst}/report.xlsx", params={"batch": "Batch B"})
    assert xlsx.status_code == 200 and "attachment" in xlsx.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(xlsx.content)).namelist()
    assert "xl/workbook.xml" in names and "xl/worksheets/sheet3.xml" in names
    sheet = zipfile.ZipFile(io.BytesIO(xlsx.content)).read("xl/worksheets/sheet3.xml").decode()
    assert student in sheet
    pdf = team.get(f"/api/institutions/{inst}/report.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_pages_and_deleting_the_account_removes_membership(monkeypatch):
    kairoz_client, inst, staff, team, student, me = _setup(monkeypatch)
    page = team.get("/institution")   # the placement cell head opens the dashboard's Overview
    assert page.status_code == 200 and "for institutions, by Kairoz" in page.text and "Sister Nivedita University" in page.text
    assert 'href="/institution"' in team.get("/progress").text
    assert kairoz_client.get("/admin/institutions").status_code == 200
    assert 'id="membership-slot"' in me.get("/privacy").text
    team.post(f"/api/institutions/{inst}/students", data={"text": student})
    me.post(f"/api/institution/membership/{inst}/respond", json={"accept": True})
    assert me.post("/api/account/delete", json={"confirm_email": student}).status_code == 200
    assert team.get(f"/api/institutions/{inst}/students").json()["items"] == []
    assert prep_db.outcomes(student) == []


def test_college_requests_an_account_and_kairoz_approves(monkeypatch):
    from fastapi.testclient import TestClient

    from job_hunting_agent.web import app

    kairoz = _email("kairoz")
    monkeypatch.setenv("JOB_AGENT_ADMIN_EMAILS", kairoz)
    # The form opens without signing in, and asks for the official email; signed in, it uses the account's email.
    anonymous = TestClient(app)
    first = anonymous.get("/institutions/request", follow_redirects=False)
    assert first.status_code == 200 and 'id="r-email"' in first.text
    officer = f"tpo.{uuid.uuid4().hex[:6]}@gmail.com"
    otp = anonymous.post("/api/auth/request-otp", data={"email": officer}).json()["dev_otp"]
    anonymous.post("/api/auth/verify", data={"email": officer, "otp": otp}, follow_redirects=False)
    page = anonymous.get("/institutions/request").text
    assert "Request a placement team account" in page and officer in page and 'id="r-email"' not in page

    assert anonymous.post("/api/institution-requests", json={"institution_name": "X", "contact_name": "Ana"}).status_code == 400
    assert anonymous.post("/api/institution-requests", json={"institution_name": "Techno College", "contact_name": "Ana",
                                                             "phone": "call me"}).status_code == 400
    sent = anonymous.post("/api/institution-requests", json={
        "institution_name": "Techno College", "contact_name": "Ana Roy", "role": "TPO", "phone": "+91 98300 12345",
        "website": "www.techno.edu.in", "students": "200 to 1,000", "extra_admins": "deputy@techno.edu.in"})
    assert sent.status_code == 200
    assert anonymous.post("/api/institution-requests", json={"institution_name": "Techno College", "contact_name": "Ana Roy"}).status_code == 409
    assert anonymous.get("/api/admin/institution-requests").status_code == 403  # not a Kairoz admin
    assert anonymous.get("/institution").status_code == 403  # nothing is created before approval

    reviewer = authenticated_client(kairoz)
    pending = reviewer.get("/api/admin/institution-requests", params={"status": "pending"}).json()["items"]
    item = next(entry for entry in pending if entry["email"] == officer)
    assert item["personal_email"] is True and item["extra_admins"] == ["deputy@techno.edu.in"]
    approved = reviewer.post(f"/api/admin/institution-requests/{item['id']}/approve", json={"name": "Techno College, Salt Lake"})
    assert approved.status_code == 200
    assert reviewer.post(f"/api/admin/institution-requests/{item['id']}/approve", json={}).status_code == 409  # decided once
    assert reviewer.post(f"/api/admin/institution-requests/{item['id']}/reject", json={}).status_code == 409

    page = anonymous.get("/institution")
    assert page.status_code == 200 and "Techno College, Salt Lake" in page.text
    mine = anonymous.get("/api/institution-requests/mine").json()
    assert mine["items"][0]["status"] == "approved" and mine["manages"][0]["name"] == "Techno College, Salt Lake"
    assert "email" not in mine["items"][0]  # the requester's view has no reviewer details


def test_rejected_request_can_be_sent_again(monkeypatch):
    kairoz = _email("kairoz")
    monkeypatch.setenv("JOB_AGENT_ADMIN_EMAILS", kairoz)
    officer = _email("officer")
    client = authenticated_client(officer)
    client.post("/api/institution-requests", json={"institution_name": "Unknown Institute", "contact_name": "Raj"})
    reviewer = authenticated_client(kairoz)
    item = next(entry for entry in reviewer.get("/api/admin/institution-requests").json()["items"] if entry["email"] == officer)
    assert reviewer.post(f"/api/admin/institution-requests/{item['id']}/reject", json={"note": "Use the college email."}).status_code == 200
    mine = client.get("/api/institution-requests/mine").json()["items"][0]
    assert mine["status"] == "rejected" and mine["decision_note"] == "Use the college email."
    assert client.get("/institution").status_code == 403
    assert client.post("/api/institution-requests", json={"institution_name": "Unknown Institute", "contact_name": "Raj"}).status_code == 200


def test_blocked_placement_officer_can_request_without_signing_in(monkeypatch):
    """Kairoz only: a new placement officer cannot sign in, so the request form works signed out."""
    from fastapi.testclient import TestClient

    from job_hunting_agent import access
    from job_hunting_agent.web import app

    kairoz = _email("kairoz")
    monkeypatch.setenv("JOB_AGENT_ADMIN_EMAILS", kairoz)
    access.set_access_mode("kairoz_only", kairoz)
    try:
        officer = f"tpo.{uuid.uuid4().hex[:6]}@college.edu.in"
        visitor = TestClient(app)
        assert visitor.post("/api/auth/request-otp", data={"email": officer}).status_code == 403   # blocked
        assert visitor.post("/api/institution-requests", json={"institution_name": "Techno College", "contact_name": "Ana"}).json()["detail"] \
            == "Enter your official email."
        sent = visitor.post("/api/institution-requests", json={"email": officer, "institution_name": "Techno College", "contact_name": "Ana Roy"})
        assert sent.status_code == 200 and sent.json()["status"] == "pending"
        assert visitor.post("/api/institution-requests", json={"email": officer, "institution_name": "Techno College",
                                                              "contact_name": "Ana Roy"}).status_code == 409   # one request at a time
        reviewer = authenticated_client(kairoz)
        item = next(entry for entry in reviewer.get("/api/admin/institution-requests", params={"status": "pending"}).json()["items"]
                    if entry["email"] == officer)
        assert reviewer.post(f"/api/admin/institution-requests/{item['id']}/approve", json={}).status_code == 200
        access.forget()
        assert visitor.post("/api/auth/request-otp", data={"email": officer}).status_code == 200    # can sign in now
    finally:
        access.set_access_mode("open", kairoz)
        access.forget()
