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
    assert admin.post(f"/api/admin/access/requests/{pending[0]['id']}/approve").status_code == 409   # already approved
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
    # Removing the domain stops new people from it; someone who already has an account keeps access.
    assert admin.delete(f"/api/admin/access/grants/{added['id']}").status_code == 200
    assert _code(TestClient(app), f"new.student@{domain}").status_code == 403
    assert student.get("/api/details").status_code == 200


def test_one_switch_opens_and_closes_sign_in(locked):
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    outsider = _email()
    assert _code(TestClient(app), outsider).status_code == 403
    assert admin.post("/api/admin/access/mode", json={"mode": "open"}).json()["mode"] == "open"
    client = authenticated_client(outsider)
    assert client.get("/api/details").status_code == 200
    assert admin.post("/api/admin/access/mode", json={"mode": "kairoz_only"}).json()["mode"] == "kairoz_only"
    assert client.get("/api/details").status_code == 200   # back to Kairoz only: people who used it keep access
    assert _code(TestClient(app), _email()).status_code == 403   # new emails have to ask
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


def _request(email: str, name: str = "Riya Sen") -> int:
    TestClient(app).post("/api/access/request", json={"email": email, "name": name, "role": "student",
                                                       "mobile": "9876543210", "organisation": "Test College"})
    return access.latest_request(email)["id"]


def _in(admin, status: str, email: str) -> bool:
    return any(item["user_email"] == email for item in admin.get("/api/admin/access", params={"requests": status}).json()["requests"])


def test_pending_approved_rejected_lists_and_history(locked):
    admin_email = f"admin-{uuid4().hex[:6]}@kairozcorporation.com"
    admin = authenticated_client(admin_email)
    first, second = _email(), _email()
    first_id, second_id = _request(first), _request(second)
    before = admin.get("/api/admin/access").json()["counts"]
    assert _in(admin, "pending", first) and _in(admin, "pending", second)

    # Pending -> Approved: can sign in.
    approved = admin.post(f"/api/admin/access/requests/{first_id}/approve").json()
    assert approved["status"] == "approved" and approved["previous_status"] == "pending"
    assert _in(admin, "approved", first) and not _in(admin, "pending", first) and access.may_sign_in(first)
    # Pending -> Rejected with a reason: cannot sign in.
    admin.post(f"/api/admin/access/requests/{second_id}/reject", json={"note": "Not a partner college"})
    row = next(item for item in admin.get("/api/admin/access", params={"requests": "rejected"}).json()["requests"] if item["user_email"] == second)
    assert row["decided_by"] == admin_email and row["decision_note"] == "Not a partner college" and not access.may_sign_in(second)
    counts = admin.get("/api/admin/access").json()["counts"]
    assert counts["pending"] == before["pending"] - 2 and counts["approved"] == before["approved"] + 1 and counts["rejected"] == before["rejected"] + 1

    # Change of mind both ways.
    admin.post(f"/api/admin/access/requests/{second_id}/approve")
    assert _in(admin, "approved", second) and access.may_sign_in(second)
    user = authenticated_client(first)
    admin.post(f"/api/admin/access/requests/{first_id}/reject", json={"note": "Left the college"})
    assert _in(admin, "rejected", first) and not access.may_sign_in(first)
    assert user.get("/api/details").status_code == 401          # signed out at once
    assert admin.post(f"/api/admin/access/requests/{first_id}/reject").status_code == 409   # already there

    steps = [(step["action"], step["actor"], step["note"]) for step in admin.get(f"/api/admin/access/requests/{first_id}/history").json()["history"]]
    assert steps == [("requested", first, ""), ("approved", admin_email, ""), ("rejected", admin_email, "Left the college")]

    # Search, and the Excel file per list.
    assert [item["user_email"] for item in admin.get("/api/admin/access", params={"requests": "rejected", "q": first}).json()["requests"]] == [first]
    sheet = admin.get("/api/admin/access/requests.xlsx", params={"status": "rejected"})
    assert sheet.status_code == 200 and sheet.content.startswith(b"PK")
    # Not for non-admins.
    assert TestClient(app).get(f"/api/admin/access/requests/{first_id}/history").status_code == 401


def test_requesting_again_and_removing_an_approved_email(locked):
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    email = _email()
    request_id = _request(email, "Riya")
    assert _request(email, "Riya Sen") == request_id            # asking again while waiting updates the same request
    assert admin.get("/api/admin/access", params={"q": email}).json()["requests"][0]["name"] == "Riya Sen"
    admin.post(f"/api/admin/access/requests/{request_id}/reject")
    new_id = _request(email)                                     # after a rejection: a new request; the old one stays as a record
    assert new_id != request_id and _in(admin, "rejected", email) and _in(admin, "pending", email)

    admin.post(f"/api/admin/access/requests/{new_id}/approve")
    grant = next(item for item in admin.get("/api/admin/access").json()["grants"] if item["value"] == email)
    admin.delete(f"/api/admin/access/grants/{grant['id']}")      # removing the email moves the request to Rejected
    assert not _in(admin, "approved", email) and not access.may_sign_in(email)
    assert admin.get(f"/api/admin/access/requests/{new_id}/history").json()["history"][-1]["action"] == "access_removed"

    ops_db.delete_user_rows(email)
    assert access.request_history(new_id) == [] and access.latest_request(email) is None


def test_placement_team_has_its_own_sign_in(locked):
    client = TestClient(app)
    person, placement = client.get("/login").text, client.get("/institution/login").text
    assert 'class="auth"' in person and 'aria-current="page">Student or teacher' in person
    assert 'class="auth is-placement"' in placement and 'aria-current="page">Placement team' in placement
    assert "Placement team sign in" in placement and 'name="next" type="hidden" value="/institution"' in placement
    assert "Placement team sign in" not in person
    assert client.get("/institution", follow_redirects=False).headers["location"] == "/institution/login"

    tpo = _email()
    institution_db.create_institution(f"College {uuid4().hex[:4]}", "test@kairozcorporation.com", [tpo])
    access.forget()
    code = client.post("/api/auth/request-otp", data={"email": tpo}).json()["dev_otp"]
    signed = client.post("/api/auth/verify", data={"email": tpo, "otp": code, "next": "/institution"}, follow_redirects=False)
    assert signed.headers["location"] == "/welcome"                      # details first
    saved = client.post("/api/details", json={"role": "placement", "name": "A Das", "institution": "Test University"})
    assert saved.json()["next"] == "/institution"
    assert client.get("/institution/login", follow_redirects=False).headers["location"] == "/institution"
    # A student using the placement sign-in still lands on the normal dashboard.
    student = _email()
    access.grant("email", student, "test@kairozcorporation.com")
    other = TestClient(app)
    code = other.post("/api/auth/request-otp", data={"email": student}).json()["dev_otp"]
    assert other.post("/api/auth/verify", data={"email": student, "otp": code, "next": "/institution"},
                      follow_redirects=False).headers["location"] == "/welcome"
    other.post("/api/details", json={"role": "student", "name": "R", "mobile": "9876543210", "course": "MBA", "batch": "1", "specialisation": "HR"})
    code = other.post("/api/auth/request-otp", data={"email": student}).json()["dev_otp"]
    assert other.post("/api/auth/verify", data={"email": student, "otp": code, "next": "/institution"},
                      follow_redirects=False).headers["location"] == "/"


def test_existing_accounts_keep_access_and_admins_can_remove_them(locked):
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    old_user = _email()
    db.ensure_user(old_user)                     # signed in before the portal was locked
    access.forget()
    assert access.access_reason(old_user) == "existing" and _code(TestClient(app), old_user).status_code == 200
    assert admin.get("/api/admin/access").json()["existing_accounts"] >= 1

    client = authenticated_client(old_user)
    assert admin.post("/api/admin/access/remove", json={"email": old_user, "note": "Left"}).status_code == 200
    assert client.get("/api/details").status_code == 401        # signed out at once
    assert _code(TestClient(app), old_user).status_code == 403
    row = next(item for item in admin.get("/api/admin/people", params={"q": old_user}).json()["people"])
    assert row["access"] == "blocked"
    removed = next(item for item in admin.get("/api/admin/access").json()["removed"] if item["value"] == old_user)
    # Removed people stay out even when sign-in is open to everyone.
    admin.post("/api/admin/access/mode", json={"mode": "open"})
    assert not access.may_sign_in(old_user)
    admin.post("/api/admin/access/mode", json={"mode": "kairoz_only"})
    assert admin.delete(f"/api/admin/access/removed/{removed['id']}").status_code == 200
    assert access.may_sign_in(old_user)
    # Same from the People page, and admins cannot be removed there.
    admin.post("/api/admin/access/remove", json={"email": old_user})
    assert admin.post("/api/admin/access/allow", json={"email": old_user}).status_code == 200 and access.may_sign_in(old_user)
    assert admin.post("/api/admin/access/remove", json={"email": "someone@kairozcorporation.com"}).status_code == 400
    assert authenticated_client(old_user).post("/api/admin/access/remove", json={"email": _email()}).status_code in (403, 428)


def test_moving_an_approved_person_to_rejected_keeps_them_out(locked):
    admin = authenticated_client(f"admin-{uuid4().hex[:6]}@kairozcorporation.com")
    email = _email()
    request_id = _request(email)
    admin.post(f"/api/admin/access/requests/{request_id}/approve")
    authenticated_client(email)                  # signs in, so now has an account
    admin.post(f"/api/admin/access/requests/{request_id}/reject")
    assert not access.may_sign_in(email)         # an account alone does not bring them back
    admin.post(f"/api/admin/access/requests/{request_id}/approve")
    assert access.may_sign_in(email)


def test_admin_sign_in_page(locked):
    client = TestClient(app)
    page = client.get("/admin/login").text
    assert 'class="auth is-admin"' in page and 'aria-current="page">Admin' in page and "Admin sign in" in page
    assert client.get("/admin/access", follow_redirects=False).headers["location"] == "/admin/login"
    assert client.get("/admin/people", follow_redirects=False).headers["location"] == "/admin/login"
    # Only admins get a code from this page.
    outsider = _email()
    access.grant("email", outsider, "test@kairozcorporation.com")
    refused = client.post("/api/auth/request-otp", data={"email": outsider, "kind": "admin"})
    assert refused.status_code == 403 and "only for Kairoz admins" in refused.json()["detail"]
    admin_email = f"admin-{uuid4().hex[:6]}@kairozcorporation.com"
    code = client.post("/api/auth/request-otp", data={"email": admin_email, "kind": "admin"}).json()["dev_otp"]
    signed = client.post("/api/auth/verify", data={"email": admin_email, "otp": code, "next": "/admin/access"}, follow_redirects=False)
    assert signed.headers["location"] == "/admin/access"
    assert client.get("/admin/login", follow_redirects=False).headers["location"] == "/admin/access"


def test_listed_emails_sign_in_without_a_request(locked, monkeypatch):
    placement, colleague, student, outsider = _email("college.example"), _email("college.example"), _email(), _email()
    admin = f"admin-{uuid4().hex[:6]}@kairozcorporation.com"
    college = f"Listed College {uuid4().hex[:6]}"
    monkeypatch.setenv("JOB_AGENT_PLACEMENT_EMAILS", f"{placement}, {colleague.upper()}, {admin}")
    monkeypatch.setenv("JOB_AGENT_DIRECT_EMAILS", student)
    access.forget()
    public = TestClient(app)
    for email in (placement, colleague, student):
        assert _code(public, email).status_code == 200          # no request needed
    assert _code(public, outsider).status_code == 403
    # Placement: the details form, then straight to their own college as head.
    head = authenticated_client(placement)
    assert head.get("/api/dashboard").status_code == 428          # details first
    saved = head.post("/api/details", json={"role": "placement", "name": "A Das", "institution": college})
    assert saved.status_code == 200 and saved.json()["next"] == "/institution"
    places = institution_db.admin_institutions(placement)
    assert [item["name"] for item in places] == [college]
    assert head.get("/api/institution/overview").status_code == 200
    # A second listed email giving the same college joins it as placement staff, not a second college.
    staff = authenticated_client(colleague)
    assert staff.post("/api/details", json={"role": "placement", "name": "B Roy", "institution": f"  {college.lower()} "}).json()["next"] == "/institution"
    assert institution_db.admin_institutions(colleague) == places
    with db.connection() as conn:
        assert ops_db._one(conn, "SELECT staff_role FROM institution_members WHERE user_email = ?", (colleague,))["staff_role"] == "staff"
    # Saving the details again does not make another college.
    head.post("/api/details", json={"role": "placement", "name": "A Das", "institution": "Another name"})
    assert len(institution_db.admin_institutions(placement)) == 1
    # A Kairoz admin on the list keeps the admin view and gets no college of their own.
    assert access.access_reason(admin) == "admin" and not institution_db.admin_institutions(admin)
    # Student or teacher: the details form, then the tool; no college is made.
    direct = authenticated_client(student)
    assert direct.get("/api/dashboard").status_code == 428
    assert direct.post("/api/details", json=STUDENT).json()["next"] == "/#run"
    assert direct.get("/api/dashboard").status_code == 200
    assert access.access_reason(student) == "listed" and not institution_db.admin_institutions(student)
    # A student-list email choosing placement staff does not get a college.
    assert direct.post("/api/details", json={"role": "placement", "name": "R Sen", "institution": "X College"}).json()["next"] != "/institution"
    # Removing access still works for listed emails.
    access.block(student, admin)
    access.forget()
    assert _code(public, student).status_code == 403
