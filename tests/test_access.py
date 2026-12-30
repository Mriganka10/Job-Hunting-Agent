"""Sign-in access (Kairoz only / open), approvals, and the details form before using the tool."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from job_hunting_agent import access, db, institution_db, ops_db
from job_hunting_agent.web import app
from tests.test_web import authenticated_client


def _email(domain: str = "example.org") -> str:
    return f"user-{uuid4().hex[:10]}@{domain}"


@pytest.fixture
def locked(monkeypatch):
    """Production defaults: Kairoz only, details form required."""
    monkeypatch.setenv("JOB_AGENT_REQUIRE_DETAILS", "on")
    access.set_access_mode("kairoz_only", "test@kairozcorporation.com")
    yield
    access.set_access_mode("open", "test@kairozcorporation.com")
    access.forget()


def _code(client: TestClient, email: str):
    return client.post("/api/auth/request-otp", data={"email": email})


STUDENT = {"role": "student", "name": "Riya Sen", "mobile": "+91 98765 43210", "course": "MBA", "batch": "2025-27",
           "specialisation": "Marketing", "cgpa": ""}


def test_kairoz_only_blocks_other_emails_and_sends_no_code(locked):
    outsider = _email()
    response = _code(TestClient(app), outsider)
    assert response.status_code == 403 and response.json()["access"] == "request"
    with db.connection() as conn:
        assert not ops_db._one(conn, "SELECT email FROM otp_codes WHERE email = ?", (outsider,))
    assert TestClient(app).post("/api/auth/register-email", data={"email": outsider, "name": "X"}).status_code == 403
    # Kairoz emails are admins and sign in without the details form.
    admin = f"admin-{uuid4().hex[:6]}@kairozcorporation.com"
    client = authenticated_client(admin)
    assert client.get("/api/dashboard").status_code == 200
    assert client.get("/admin/access").status_code == 200 and client.get("/admin/people").status_code == 200


def test_request_access_then_approve(locked):
    outsider = _email()
    public = TestClient(app)
    sent = public.post("/api/access/request", json={"email": outsider, "name": "Riya Sen", "role": "student",
                                                     "mobile": "+91 98765 43210", "organisation": "Test College", "message": "Placement drive"})
    assert sent.status_code == 200 and sent.json()["status"] == "requested"
    assert public.post("/api/access/request", json={"email": outsider, "name": "Riya", "role": "student", "mobile": "12",
                                                     "organisation": "X"}).status_code == 400   # bad mobile
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    pending = [item for item in admin.get("/api/admin/access").json()["requests"] if item["user_email"] == outsider]
    assert pending and pending[0]["organisation"] == "Test College"
    # A non-admin cannot decide.
    other = _email()
    access.grant("email", other, "test@kairozcorporation.com")
    other_client = authenticated_client(other)
    assert other_client.post(f"/api/admin/access/requests/{pending[0]['id']}/approve").status_code == 428  # details first
    other_client.post("/api/details", json=STUDENT)
    assert other_client.post(f"/api/admin/access/requests/{pending[0]['id']}/approve").status_code == 403

    assert admin.post(f"/api/admin/access/requests/{pending[0]['id']}/approve").json()["status"] == "approved"
    assert admin.post(f"/api/admin/access/requests/{pending[0]['id']}/approve").status_code == 404   # already decided
    client = authenticated_client(outsider)
    # The details form comes first, and it starts empty.
    assert client.get("/", follow_redirects=False).headers["location"] == "/welcome"
    assert client.get("/api/details").json() == {"details": None, "required": True}


def test_placement_staff_request_needs_no_mobile(locked):
    outsider = _email()
    sent = TestClient(app).post("/api/access/request", json={"email": outsider, "name": "P Sen", "role": "placement",
                                                              "organisation": "Test University"})
    assert sent.status_code == 200
    assert access.latest_request(outsider)["mobile"] == ""
    assert TestClient(app).post("/api/access/request", json={"email": _email(), "name": "P", "role": "placement",
                                                             "organisation": ""}).json()["detail"] == "Enter your institution name."


def test_domain_and_email_grants_and_removal_signs_out(locked):
    domain = f"college{uuid4().hex[:6]}.edu.in"
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    assert admin.post("/api/admin/access/grants", json={"kind": "domain", "value": "gmail.com"}).status_code == 400
    added = admin.post("/api/admin/access/grants", json={"kind": "domain", "value": "@" + domain}).json()
    assert added["value"] == domain
    student = authenticated_client(f"a.student@{domain}")
    assert student.get("/api/details").status_code == 200
    # Removing the domain signs its users out on their next request.
    assert admin.delete(f"/api/admin/access/grants/{added['id']}").status_code == 200
    assert student.get("/api/details").status_code == 401
    assert _code(TestClient(app), f"a.student@{domain}").status_code == 403


def test_one_switch_opens_and_closes_sign_in(locked):
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    outsider = _email()
    assert _code(TestClient(app), outsider).status_code == 403
    assert admin.post("/api/admin/access/mode", json={"mode": "open"}).json()["mode"] == "open"
    client = authenticated_client(outsider)
    assert client.get("/api/details").status_code == 200
    assert admin.post("/api/admin/access/mode", json={"mode": "kairoz_only"}).json()["mode"] == "kairoz_only"
    assert client.get("/api/details").status_code == 401   # back to Kairoz only: signed out
    assert admin.post("/api/admin/access/mode", json={"mode": "everyone"}).status_code == 400


def test_trusted_email_and_placement_invitations(locked, monkeypatch):
    trusted = _email("partner.example")
    monkeypatch.setenv("JOB_AGENT_TRUSTED_EMAILS", trusted)
    client = authenticated_client(trusted)
    assert client.get("/", follow_redirects=False).status_code == 200      # no details form
    assert client.get("/admin/access").status_code == 403                  # allowed, not an admin
    # Students invited by an institution Kairoz created can sign in.
    tpo = _email()
    institution = institution_db.create_institution(f"College {uuid4().hex[:4]}", "test@kairozcorporation.com", [tpo])
    student = _email()
    institution_db.invite_students(institution, [{"email": student, "batch": "2025-27", "course": "MBA", "specialisation": "HR"}],
                                   invited_by="tpo@example.org")
    access.forget()
    invited = authenticated_client(student)
    assert invited.get("/api/details").json()["details"] is None
    # The college's placement team can sign in too; their form asks only name and institution.
    placement = authenticated_client(tpo)
    assert placement.get("/api/details").json()["details"] is None
    assert placement.post("/api/details", json={"role": "placement", "name": "A Das", "institution": ""}).status_code == 400
    saved = placement.post("/api/details", json={"role": "placement", "name": "A Das", "institution": "Test University"})
    assert saved.status_code == 200
    details = access.details_for(tpo)
    assert details["institution"] == "Test University" and details["mobile"] == ""


def test_details_form_is_required_and_checked(locked):
    email = _email()
    access.grant("email", email, "test@kairozcorporation.com")
    client = authenticated_client(email)
    assert client.get("/api/dashboard").status_code == 428
    assert client.get("/progress", follow_redirects=False).headers["location"] == "/welcome"
    assert client.get("/privacy").status_code == 200       # privacy rights stay reachable
    assert client.post("/api/details", json={**STUDENT, "course": ""}).status_code == 400
    assert "10-point" in client.post("/api/details", json={**STUDENT, "cgpa": "11"}).json()["detail"]
    assert client.post("/api/details", json={**STUDENT, "role": "teacher"}).status_code == 400   # teacher fields missing
    saved = client.post("/api/details", json=STUDENT)
    assert saved.status_code == 200 and saved.json()["next"] == "/#run"
    assert client.get("/api/dashboard").status_code == 200
    assert db.account_name(email) == "Riya Sen"     # used in greetings
    teacher = {"role": "teacher", "name": "Dr A Roy", "mobile": "9876543210", "subject": "Finance", "department": "Management",
               "experience_years": "12"}
    assert client.post("/api/details", json=teacher).json()["next"] == "/privacy"
    assert access.details_for(email)["subject"] == "Finance"


def test_people_page_is_for_admins_and_deletion_removes_details(locked):
    email = _email()
    access.grant("email", email, "test@kairozcorporation.com")
    client = authenticated_client(email)
    client.post("/api/details", json={**STUDENT, "cgpa": "8.4"})
    assert client.get("/api/admin/people").status_code == 403
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    row = next(item for item in admin.get("/api/admin/people", params={"q": email}).json()["people"])
    assert row["course"] == "MBA" and row["cgpa"] == "8.4" and row["access"] == "email"
    sheet = admin.get("/api/admin/people.xlsx", params={"role": "student"})
    assert sheet.status_code == 200 and sheet.content.startswith(b"PK")
    exported = client.get("/api/account/export").json()
    assert exported["your_details"]["mobile"] == "+91 98765 43210"

    ops_db.delete_user_rows(email)
    access.forget()
    assert access.details_for(email) is None and not access.may_sign_in(email)
