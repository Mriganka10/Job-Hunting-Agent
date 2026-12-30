"""Institutional dashboard, Version 1: the checks in the framework's build order.

- readiness from the student's own resume only, the agreed formula and levels (hand-worked samples)
- staff of college A cannot open college B; a Finance director cannot open a Marketing student; Deans only view
- a list with wrong and duplicate rows is rejected with clear messages
- resume only for a student who agreed to the new wording; withdrawal works at once
- every count on Overview equals the length of the list it opens
- every ineligible student shows a correct reason
- placement percentage and median salary match a hand-worked sample
"""

import json
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from job_hunting_agent import access, campus, campus_db, db, institution_db, ops_db, readiness
from job_hunting_agent.ops_db import J, _q
from job_hunting_agent.web import app
from tests.test_web import authenticated_client


def _email(tag: str = "s") -> str:
    return f"{tag}-{uuid4().hex[:10]}@college.example.org"


def _ago(days: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def add_test(email: str, percent: float, *, total: int = 20, difficulty: str = "mixed", days_ago: float = 1) -> None:
    with db.connection() as conn:
        _q(conn, """INSERT INTO mock_test_records (user_email, status, test_length, difficulty, topics, questions, answers, score, total,
                    score_percent, scorecard, started_at, completed_at, created_at, updated_at)
                    VALUES (?, 'completed', 'standard', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
           (db.normalize_email(email), difficulty, J([]), J([]), J({}), int(total * percent / 100), total, percent, J({}),
            _ago(days_ago), _ago(days_ago), _ago(days_ago), _ago(days_ago)))


def add_interview(email: str, score: int, *, questions: int = 8, days_ago: float = 1, status: str = "completed") -> None:
    groups = [{"name": "Role", "questions": [{"q": f"Question {n}"} for n in range(questions)]}]
    with db.connection() as conn:
        _q(conn, """INSERT INTO mock_interview_records (user_email, status, region, accent, roles, skills, questions, answers, score, feedback,
                    started_at, completed_at, created_at, updated_at) VALUES (?, ?, 'India', 'Indian', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
           (db.normalize_email(email), status, J([]), J([]), J(groups), J([]), score, J({}), _ago(days_ago),
            _ago(days_ago) if status == "completed" else None, _ago(days_ago), _ago(days_ago)))


def add_run(email: str, ats: int, *, own: bool | None = True, days_ago: float = 1, summary: dict | None = None) -> None:
    with db.connection() as conn:
        _q(conn, """INSERT INTO run_records (user_email, trigger, ats_score, job_count, application_summary, output_dir, generated_at, payload,
                    created_at, profile_summary, own_resume) VALUES (?, 'manual', ?, 0, ?, '', ?, ?, ?, ?, ?)""",
           (db.normalize_email(email), ats, J({}), _ago(days_ago), J({}), _ago(days_ago), json.dumps(summary or {}),
            None if own is None else (1 if own else 0)))


def set_last_login(email: str, days_ago: float, *, registered_days_ago: float | None = None) -> None:
    with db.connection() as conn:
        _q(conn, "UPDATE users SET last_login_at = ? WHERE email = ?", (_ago(days_ago), db.normalize_email(email)))
        if registered_days_ago is not None:
            _q(conn, "UPDATE users SET created_at = ? WHERE email = ?", (_ago(registered_days_ago), db.normalize_email(email)))


def practise(email: str, *, ats: int, tests: list[float], interviews: list[int]) -> None:
    add_run(email, ats)
    for index, value in enumerate(tests):
        add_test(email, value, days_ago=1 + index)
    for index, value in enumerate(interviews):
        add_interview(email, value, days_ago=2 + index)


class College:
    """One college with Finance and Marketing, a 2025-2027 batch, a head and sharing students."""

    def __init__(self, name: str = "Test College") -> None:
        self.head_email = _email("head")
        self.id = institution_db.create_institution(f"{name} {uuid4().hex[:4]}", "kairoz@kairozcorporation.com", [self.head_email])
        self.finance = campus_db.add_programme(self.id, "MBA", "Finance")
        self.marketing = campus_db.add_programme(self.id, "MBA", "Marketing")
        self.batch = campus_db.add_batch(self.id, 2025, 2027)
        self.head = authenticated_client(self.head_email)
        self.students: dict[str, TestClient] = {}

    def student(self, programme: int, *, cgpa: float = 8.0, backlogs: int = 0, roll: str = "", agree: bool = True,
                verified: bool = True) -> str:
        email = _email()
        campus_db.import_students(self.id, [{"email": email, "roll_no": roll or uuid4().hex[:8], "programme_id": programme,
                                             "batch_id": self.batch, "cgpa": cgpa, "cgpa_scale": 10, "backlogs": backlogs}], self.head_email)
        member = campus_db.member_by_email(self.id, email)
        if not verified:
            with db.connection() as conn:
                _q(conn, "UPDATE institution_members SET verified_at = NULL, verified_by = '' WHERE id = ?", (member["id"],))
        client = authenticated_client(email)
        if agree:
            assert client.post("/api/student/sharing", json={"agree": True}).status_code == 200
        self.students[email] = client
        return email

    def member_id(self, email: str) -> int:
        return int(campus_db.member_by_email(self.id, email)["id"])

    def staff(self, role: str, programme: int = 0) -> TestClient:
        email = _email(role)
        campus_db.set_staff(self.id, email, role, programme, self.head_email)
        access.forget(email)
        return authenticated_client(email)


# ------------------------------------------------------------------ readiness formula
@pytest.mark.parametrize(("resume", "tests", "interviews", "weeks", "total", "level"), [
    (82, [70, 70], [64], 3, 72, "improving"),                     # the documents' worked example: 71.95 shown as 72
    (90, [80, 80, 80], [80], 4, 86, "job_ready"),                  # 22.5 + 24 + 24 + 15 = 85.5
    (90, [80, 80], [55], 4, 78, "improving"),                      # 75+ but interviews below 60
    (60, [60, 60], [60], 4, 66, "improving"),                      # 15 + 18 + 18 + 15
    (40, [40, 45], [30], 1, 36, "needs_attention"),                # 10 + 12.75 + 9 + 3.75 = 35.5
    (100, [100, 100], [100], 0, 85, "job_ready"),                  # no practice weeks still reaches 85
    (75, [75, 75], [75], 4, 79, "job_ready"),                      # 18.75 + 22.5 + 22.5 + 15 = 78.75
    (50, [50, 50], [50], 0, 43, "needs_attention"),                # 12.5 + 15 + 15 = 42.5 -> 43
    (70, [90, 50, 70, 10], [60, 80, 100, 0], 2, 70, "improving"),  # last three only: 17.5 + 21 + 24 + 7.5
    (None, [80, 80], [80], 4, None, "not_assessed"),               # no resume score
])
def test_hand_worked_scores(resume, tests, interviews, weeks, total, level):
    result = readiness.score(resume, tests, interviews, weeks)
    assert result["total"] == total and result["level"] == level


def test_worked_example_and_not_assessed_rules():
    result = readiness.score(82, [70, 70], [64], 3)
    assert result["exact"] == 71.95 and result["weakest"] == "interviews" and result["level_name"] == "Improving"
    assert readiness.score(80, [80], [80], 4)["level"] == "not_assessed"        # one qualifying test
    assert readiness.score(80, [80, 80], [], 4)["missing"] == ["interviews"]
    with pytest.raises(ValueError, match="add up to 100"):
        readiness.validate_settings({"resume": 30, "tests": 30, "interviews": 30, "consistency": 30}, readiness.DEFAULT_CUTOFFS)
    with pytest.raises(ValueError, match="below the Job Ready"):
        readiness.validate_settings(readiness.DEFAULT_WEIGHTS, {"ready": 60, "part": 60, "improving": 70})


def test_qualifying_records_and_own_resume_only():
    email = _email()
    db.ensure_user(email)
    add_run(email, 82)
    add_run(email, 99, own=False, days_ago=0.5)       # a New search with someone else's resume
    add_test(email, 70, days_ago=1)
    add_test(email, 70, days_ago=8)
    add_test(email, 100, total=10, days_ago=2)        # too short
    add_test(email, 100, difficulty="easy", days_ago=3)  # easy only
    add_interview(email, 64, days_ago=15)
    add_interview(email, 100, questions=5, days_ago=2)   # too short
    add_interview(email, 100, status="started", days_ago=1)
    set_last_login(email, 40)
    result = readiness.for_student(email)
    # weeks with a completed test or interview: 0 (1-3 days), 1 (8 days), 2 (15 days) -> 3 of 4
    assert result["parts"] == {"resume": 82.0, "tests": 70.0, "interviews": 64.0, "consistency": 75.0}
    assert result["total"] == 72 and result["level"] == "improving"


def test_old_runs_count_only_when_name_and_email_match():
    email = _email()
    db.ensure_user(email)
    access.save_details(email, {"role": "student", "name": "Riya Sen", "mobile": "9876543210", "course": "MBA", "batch": "1",
                                "specialisation": "HR"})
    add_run(email, 50, own=None, summary={"name": "RIYA K SEN", "email": email.upper()}, days_ago=3)
    add_run(email, 95, own=None, summary={"name": "Arjun Rao", "email": "arjun@example.org"}, days_ago=1)
    assert readiness.for_student(email)["parts"]["resume"] == 50.0


def test_students_and_teachers_run_only_their_own_resume(monkeypatch, tmp_path):
    from job_hunting_agent import own_resume

    monkeypatch.setenv("JOB_AGENT_OWN_RESUME_ONLY", "on")
    email = _email()
    db.ensure_user(email)
    access.save_details(email, {"role": "student", "name": "Riya Sen", "mobile": "9876543210", "course": "MBA", "batch": "1",
                                "specialisation": "HR"})
    mine = tmp_path / "mine.txt"
    mine.write_text(f"Riya Sen\n{email}\n+91 98765 43210\n\nSkills\nExcel, SQL\n")
    theirs = tmp_path / "theirs.txt"
    theirs.write_text("Arjun Rao\narjun.rao@gmail.com\n+91 91234 56789\n\nSkills\nPython\n")
    wrong_name = tmp_path / "wrong.txt"
    wrong_name.write_text(f"Arjun Rao\n{email}\n\nSkills\nPython\n")
    own_resume.check(mine, email, typed_name="Riya Sen", typed_email=email)
    with pytest.raises(ValueError, match="belongs to arjun.rao@gmail.com"):
        own_resume.check(theirs, email)
    with pytest.raises(ValueError, match="does not match your account name"):
        own_resume.check(wrong_name, email)
    with pytest.raises(ValueError, match="Use your own email"):
        own_resume.check(mine, email, typed_email="someone@else.org")
    admin = f"admin-{uuid4().hex[:6]}@kairozcorporation.com"
    own_resume.check(theirs, admin)                       # admins may run any resume
    assert not own_resume.is_own(theirs, admin)           # ... and it does not count as theirs
    assert own_resume.same_name("Sen Riya", "Riya K. Sen") and not own_resume.same_name("Riya Das", "Riya Sen")


# ------------------------------------------------------------------ access and scoping
def test_college_a_cannot_see_college_b_and_directors_see_their_programme():
    a, b = College("A"), College("B")
    a_student, b_student = a.student(a.finance), b.student(b.finance)
    marketing_student = a.student(a.marketing)
    assert a.head.get(f"/api/institution/students/{a.member_id(a_student)}").status_code == 200
    assert a.head.get(f"/api/institution/students/{b.member_id(b_student)}").status_code == 404
    assert b_student not in {row["email"] for row in a.head.get("/api/institution/students").json()["items"]}
    # The college comes from the login, never from the address: a forged cookie is ignored.
    a.head.cookies.set("jha_college", str(b.id))
    assert a.head.get("/api/institution/me").json()["college"]["id"] == a.id
    a.head.cookies.delete("jha_college")

    director = a.staff("director", a.finance)
    emails = {row["email"] for row in director.get("/api/institution/students").json()["items"]}
    assert a_student in emails and marketing_student not in emails
    assert director.get(f"/api/institution/students/{a.member_id(marketing_student)}").status_code == 404
    assert director.get("/api/institution/students", params={"programme": a.marketing}).json()["total"] == 0   # the filter cannot widen it
    assert director.post(f"/api/institution/students/{a.member_id(a_student)}/notes", json={"note": "Spoke to her"}).status_code == 200
    assert director.patch(f"/api/institution/students/{a.member_id(a_student)}/verify").status_code == 403

    dean = a.staff("dean")
    assert len(dean.get("/api/institution/students").json()["items"]) == 2
    assert dean.get(f"/api/institution/students/{a.member_id(marketing_student)}").status_code == 200
    assert dean.post("/api/institution/follow-ups", json={"member_id": a.member_id(a_student), "reason": "x"}).status_code == 403
    assert dean.put("/api/institution/settings", json={"salary_basis": "fixed"}).status_code == 403
    assert dean.post(f"/api/institutions/{a.id}/students", data={"text": _email()}).status_code == 403   # older endpoints too
    # The head can preview a Dean's view; that preview cannot change anything.
    assert a.head.get("/api/institution/me", params={"as": "dean"}).json()["role"] == "dean"
    assert a.head.put("/api/institution/settings", params={"as": "dean"}, json={"salary_basis": "fixed"}).status_code == 403
    assert a.head.get("/api/institution/students", params={"as": "director", "as_programme": a.marketing}).json()["total"] == 1
    # Staff cannot preview other roles.
    staff = a.staff("staff")
    assert staff.get("/api/institution/me", params={"as": "head"}).json()["role"] == "staff"
    assert staff.put("/api/institution/settings", json={"salary_basis": "fixed"}).status_code == 403
    # A student is never staff.
    assert a.students[a_student].get("/api/institution/overview").status_code == 403


def test_consent_resume_and_withdrawal():
    college = College()
    email = college.student(college.finance, agree=False)
    client = college.students[email]
    member = college.member_id(email)
    assert college.head.get(f"/api/institution/students/{member}").status_code == 403      # not agreed yet
    sharing = client.get("/api/student/sharing").json()
    assert sharing["membership"]["status"] == "invited" and "placement cell, Dean and programme director" in sharing["wording"]
    assert client.post("/api/student/sharing", json={"agree": False}).status_code == 400   # the box is not ticked for them
    # The first wording (scores only) does not open the resume.
    institution_db.respond(email, college.id, True)
    record = college.head.get(f"/api/institution/students/{member}").json()
    assert record["consent_version"] == 1 and not record["resume_available"]
    assert college.head.get(f"/api/institution/students/{member}/resume").status_code == 403
    assert client.get("/api/student/sharing").json()["membership"]["needs_new_consent"]
    client.post("/api/student/sharing", json={"agree": True})
    assert college.head.get(f"/api/institution/students/{member}").json()["resume_available"]
    assert college.head.get(f"/api/institution/students/{member}/resume").status_code == 404   # agreed, but no resume uploaded
    history = [item["action"] for item in college.head.get(f"/api/institution/students/{member}").json()["consent"]]
    assert history[:2] == ["given", "given"]
    # Withdrawal takes effect straight away.
    assert client.delete("/api/student/sharing").status_code == 200
    assert college.head.get(f"/api/institution/students/{member}").status_code == 403
    assert email not in {row["email"] for row in college.head.get("/api/institution/students").json()["items"]}
    row = campus_db.member_by_email(college.id, email)
    assert row["withdrawn_at"] and row["status"] == "left"
    # Declining an invitation is recorded too.
    other = college.student(college.finance, agree=False)
    assert college.students[other].post("/api/student/sharing/decline").json()["status"] == "declined"
    assert campus_db.member_by_email(college.id, other)["declined_at"]


def test_resume_link_expires_and_is_logged(tmp_path):
    college = College()
    email = college.student(college.finance)
    resume = tmp_path / "cv.pdf"
    resume.write_bytes(b"%PDF-1.4 test")
    db.save_user_profile(email, {}, resume_path=str(resume), resume_name="cv.pdf")
    link = college.head.get(f"/api/institution/students/{college.member_id(email)}/resume")
    assert link.status_code == 200
    assert college.head.get(link.json()["url"]).content == b"%PDF-1.4 test"
    assert authenticated_client(_email()).get(link.json()["url"]).status_code == 410     # the link is only for the person who opened it
    actions = {item["action"] for item in campus_db.access_log(college.id)}
    assert "resume_opened" in actions


# ------------------------------------------------------------------ academic details and import
def test_import_rejects_wrong_and_duplicate_rows_with_clear_messages():
    college = College()
    taken = college.student(college.finance, roll="R-100")
    text = ("email,roll_no,programme,specialisation,batch,cgpa,backlogs\n"
            "good@college.example.org,R-1,MBA,Finance,2025-2027,7.5,0\n"
            "good@college.example.org,R-2,MBA,Finance,2025-2027,7,0\n"
            "two@college.example.org,R-1,MBA,Finance,2025-2027,7,0\n"
            "not-an-email,R-3,MBA,Finance,2025-2027,7,0\n"
            "three@college.example.org,R-4,PGDM,Fin,2025-2027,7,0\n"
            "four@college.example.org,R-5,MBA,Finance,2024-2026,7,0\n"
            "five@college.example.org,R-6,MBA,Finance,2025-2027,11,0\n"
            f"six@college.example.org,R-100,MBA,Finance,2025-2027,7,0\n")
    response = college.head.post("/api/institution/students/import", data={"text": text, "send_email": "false"})
    assert response.status_code == 422 and response.json()["detail"].startswith("Nothing was imported")
    errors = "\n".join(response.json()["errors"])
    assert "Row 3: email good@college.example.org is also on row 2" in errors
    assert "Row 4: roll number R-1 is also on row 2" in errors
    assert "Row 5: email 'not-an-email' is not valid" in errors
    assert "Row 6: programme 'PGDM Fin' is not in your programme list" in errors
    assert "Row 7: batch '2024-2026' is not in your batch list" in errors
    assert "Row 8: cgpa must be from 0 to 10" in errors
    assert f"Row 9: roll number R-100 already belongs to {taken}" in errors
    assert campus_db.member_by_email(college.id, "good@college.example.org") is None      # nothing was saved
    fine = college.head.post("/api/institution/students/import", data={"text": text.split("\n")[0] + "\n" + text.split("\n")[1], "send_email": "false"})
    assert fine.json()["invited"] == ["good@college.example.org"]
    row = campus_db.member_by_email(college.id, "good@college.example.org")
    assert row["verified_at"] and row["programme_id"] == college.finance and row["cgpa"] == 7.5
    dean = college.staff("dean")
    assert dean.post("/api/institution/students/import", data={"text": text}).status_code == 403


def test_student_academic_details_need_college_confirmation():
    college = College()
    email = college.student(college.finance)
    client = college.students[email]
    form = {"roll_no": "FIN-7", "programme_id": college.finance, "batch_id": college.batch, "cgpa": "6.4", "cgpa_scale": "10",
            "backlogs": "1", "career_plan": "job", "marks_10": "88", "marks_12": "84", "marks_graduation": "71", "work_months": "6"}
    assert client.put("/api/student/academics", json={**form, "cgpa": "12"}).status_code == 400
    assert client.put("/api/student/academics", json={**form, "programme_id": 999999}).status_code == 400
    assert client.put("/api/student/academics", json={**form, "career_plan": ""}).status_code == 400
    assert client.put("/api/student/academics", json=form).status_code == 200
    member = college.member_id(email)
    assert not college.head.get(f"/api/institution/students/{member}").json()["verified_at"]   # the student's change waits
    assert college.head.patch(f"/api/institution/students/{member}/verify").status_code == 200
    record = college.head.get(f"/api/institution/students/{member}").json()
    assert record["verified_by"] == college.head_email and record["academics"]["marks_12"] == 84
    other = college.student(college.finance)
    assert college.students[other].put("/api/student/academics", json=form).json() == {"detail": "Roll number FIN-7 is already used by another student of this college."}


# ------------------------------------------------------------------ overview, follow-up
def test_every_overview_count_equals_the_list_it_opens():
    college = College()
    ready = college.student(college.finance)
    practise(ready, ats=90, tests=[85, 80], interviews=[80])
    improving = college.student(college.finance)
    practise(improving, ats=82, tests=[70, 70], interviews=[64])
    weak = college.student(college.marketing)
    practise(weak, ats=40, tests=[40, 40], interviews=[30])
    idle = college.student(college.marketing)
    set_last_login(idle, 25, registered_days_ago=30)
    college.student(college.finance, agree=False)            # invited and registered, not sharing
    campus_db.import_students(college.id, [{"email": _email()}], college.head_email)   # invited, never signed in

    head = college.head
    data = head.get("/api/institution/overview").json()
    assert (data["invited"], data["registered"], data["agreed"], data["not_agreed"]) == (6, 5, 4, 2)
    assert data["levels"] == {"job_ready": 1, "improving": 1, "needs_attention": 1, "not_assessed": 1}
    assert data["invited"] == head.get("/api/institution/invitations").json()["total"]
    assert data["registered"] == head.get("/api/institution/invitations", params={"registered": "yes"}).json()["total"]
    assert data["agreed"] == head.get("/api/institution/students").json()["total"]
    assert data["active_7"] == head.get("/api/institution/students", params={"active": "7"}).json()["total"] == 3
    for level, count in data["levels"].items():
        assert head.get("/api/institution/students", params={"level": level}).json()["total"] == count
    assert data["help_total"] == head.get("/api/institution/follow-ups").json()["total"]
    finance = head.get("/api/institution/overview", params={"programme": college.finance}).json()
    assert finance["agreed"] == head.get("/api/institution/students", params={"programme": college.finance}).json()["total"] == 2
    # Names of students who have not agreed are never sent.
    assert all(row["email"] in college.students and campus_db.member_by_email(college.id, row["email"])["status"] == "active"
               for row in head.get("/api/institution/students").json()["items"])


def test_follow_up_rules_reasons_and_handling():
    college = College()
    weak = college.student(college.finance)
    practise(weak, ats=40, tests=[40, 40], interviews=[30])
    idle = college.student(college.finance)
    set_last_login(idle, 26, registered_days_ago=40)
    fine = college.student(college.finance)
    practise(fine, ats=90, tests=[85, 85], interviews=[85])
    campus.compute_institution(college.id)
    rows = {row["email"]: row for row in college.head.get("/api/institution/follow-ups").json()["items"]}
    assert rows[weak]["reason_text"] == "Score is 35"     # 10 + 12 + 9 + 3.75 (one active week)
    assert "No activity for 26 days" in rows[idle]["reason_text"] and "Registered 40 days ago, not assessed" in rows[idle]["reason_text"]
    assert fine not in rows
    # A drop of 10 points in 30 days (now 77: 22.5 + 25.5 + 25.5 + 3.75).
    assert campus_db.latest_scores(college.id)[fine]["total"] == 77
    with db.connection() as conn:
        _q(conn, "INSERT INTO institution_readiness (institution_id, user_email, score_date, total, level, computed_at) VALUES (?, ?, ?, 87, 'job_ready', ?)",
           (college.id, fine, campus.day_minus(campus.today(), 10), time.time()))
    campus.compute_institution(college.id)
    rows = {row["email"]: row for row in college.head.get("/api/institution/follow-ups").json()["items"]}
    assert rows[fine]["reason_text"] == "Score fell 10 points in 30 days"
    # Nightly again: nobody is added twice for the same reason.
    campus.compute_institution(college.id)
    assert len([case for case in campus_db.follow_ups(college.id, status="open") if case["user_email"] == weak]) == 1
    # Assign, due date, status, note, close.
    staff_email = college.head_email
    case = rows[weak]["id"]
    assert college.head.patch(f"/api/institution/follow-ups/{case}", json={"assigned_to": "nobody@else.org"}).status_code == 400
    assert college.head.patch(f"/api/institution/follow-ups/{case}", json={"assigned_to": staff_email, "due_on": "2027-01-15",
                                                                           "status": "in_progress", "note": "Mock interview on Friday"}).status_code == 200
    mine = college.head.get("/api/institution/follow-ups", params={"assigned": "me"}).json()["items"]
    assert [row["email"] for row in mine] == [weak] and mine[0]["due_on"] == "2027-01-15"
    college.head.patch(f"/api/institution/follow-ups/{case}", json={"status": "closed"})
    assert weak not in {row["email"] for row in college.head.get("/api/institution/follow-ups").json()["items"]}
    assert weak in {row["email"] for row in college.head.get("/api/institution/follow-ups", params={"status": "closed"}).json()["items"]}
    notes = college.head.get(f"/api/institution/students/{college.member_id(weak)}").json()["notes"]
    assert notes[0]["note"] == "Mock interview on Friday"
    # Added by hand, with the reason.
    college.head.post("/api/institution/follow-ups", json={"member_id": college.member_id(fine), "reason": "Asked for help with case studies"})
    assert "Asked for help with case studies" in {row["email"]: row for row in college.head.get("/api/institution/follow-ups").json()["items"]}[fine]["reason_text"]


# ------------------------------------------------------------------ job descriptions
JD_TEXT = """Financial Analyst, Meridian Capital
We are hiring MBA Finance graduates for our corporate finance team in Mumbai.
Responsibilities: build financial models, prepare monthly MIS reports, support budgeting and forecasting.
Requirements: Advanced Excel, financial modelling, valuation, SQL and strong communication skills.
Minimum CGPA 6.5 with no active backlogs."""

def test_eligibility_reasons_and_shortlist():
    college = College()
    good = college.student(college.finance, cgpa=7.2)
    low = college.student(college.finance, cgpa=6.4)
    backlog = college.student(college.finance, cgpa=8, backlogs=2)
    marketing = college.student(college.marketing, cgpa=9)
    unconfirmed = college.student(college.finance, cgpa=9, verified=False)
    created = college.head.post("/api/institution/jobs", data={"text": JD_TEXT,
                                                               "company": "Meridian Capital", "title": "Financial Analyst", "min_cgpa": "6.5",
                                                               "max_backlogs": "0", "programme_ids": str(college.finance), "share": "false"})
    assert created.status_code == 200, created.json()
    jd = created.json()["id"]
    found = college.head.get(f"/api/institution/jobs/{jd}/matches").json()
    assert [item["email"] for item in found["eligible"]] == [good]
    reasons = {item["email"]: item["reason"] for item in found["ineligible"]}
    assert reasons[low] == "CGPA 6.4, needs 6.5"
    assert reasons[backlog] == "2 active backlogs, allowed 0"
    assert reasons[marketing] == "Programme MBA Marketing, job is for MBA Finance"
    assert reasons[unconfirmed] == "Academic details not confirmed yet"
    # No resume or skills yet: no match figure rather than 0%; the readiness level is shown beside it, not mixed in.
    assert found["eligible"][0]["match_percent"] is None and found["eligible"][0]["level"] == "not_assessed"
    assert college.head.patch(f"/api/institution/jobs/{jd}/matches", json={"member_id": college.member_id(low), "shortlisted": True}).status_code == 409
    assert college.head.patch(f"/api/institution/jobs/{jd}/matches", json={"member_id": college.member_id(good), "shortlisted": True}).json()["shortlisted"]
    jobs = college.head.get("/api/institution/jobs").json()["items"]
    assert jobs[0]["eligible"] == 1 and jobs[0]["shortlisted"] == 1
    assert college.head.get("/api/institution/overview").json()["jobs"][0]["eligible"] == 1
    # Loosening a rule changes the list.
    college.head.patch(f"/api/institution/jobs/{jd}", json={"min_cgpa": "6"})
    assert low in {item["email"] for item in college.head.get(f"/api/institution/jobs/{jd}/matches").json()["eligible"]}
    sheet = college.head.get(f"/api/institution/jobs/{jd}/shortlist.xlsx")
    assert sheet.status_code == 200 and sheet.content.startswith(b"PK")
    assert college.staff("dean").post("/api/institution/jobs", data={"text": JD_TEXT}).status_code == 403


# ------------------------------------------------------------------ outcomes and reports
def test_placement_percent_median_salary_and_nirf_match_a_hand_worked_sample():
    college = College()
    pay = {}
    students = [college.student(college.finance) for _ in range(5)]
    for email, fixed, variable in zip(students[:3], (600000, 800000, 1000000), (100000, 0, 300000), strict=True):
        member = college.member_id(email)
        added = college.head.post(f"/api/institution/students/{member}/offers",
                                  data={"company": "Meridian", "fixed_pay": str(fixed), "variable_pay": str(variable), "accepted": "true",
                                        "joining_on": "2027-07-01", "offered_on": "2027-01-10"})
        pay[email] = added.json()["id"]
        assert college.head.put(f"/api/institution/students/{member}/outcome", json={"outcome": "placed", "offer_id": pay[email]}).status_code == 200
    college.head.put(f"/api/institution/students/{college.member_id(students[3])}/outcome", json={"outcome": "higher_studies"})
    # A student's own unconfirmed offer does not count.
    student = college.students[students[4]]
    student.post("/api/student/offers", data={"company": "Lumen", "fixed_pay": "2000000", "accepted": "true", "joining_on": "2027-07-01"})
    offer = campus_db.offers(college.id, students[4])[0]["id"]
    assert student.put("/api/student/outcome", json={"outcome": "placed", "offer_id": offer}).json()["needs_confirmation"]
    # Placed needs an accepted offer with a joining date, confirmed.
    unaccepted = college.head.post(f"/api/institution/students/{college.member_id(students[4])}/offers", data={"company": "Quanta", "fixed_pay": "500000"}).json()["id"]
    assert college.head.put(f"/api/institution/students/{college.member_id(students[4])}/outcome",
                            json={"outcome": "placed", "offer_id": unaccepted}).status_code == 400
    total = college.head.get("/api/institution/reports/summary").json()["total"]
    assert (total["graduating"], total["placed"], total["higher_studies"]) == (5, 3, 1)
    assert total["placement_percent"] == 60.0 and total["higher_studies_percent"] == 20.0
    assert total["median_fixed"] == 800000 and total["median_total"] == 800000      # totals: 700000, 800000, 1300000
    assert campus.nirf_marks(96, 6, 120) == 34.0                                     # the documents' NIRF example
    saved = college.head.post("/api/institution/reports/close-season", json={"year": 2027}).json()["saved"]
    overall = next(item for item in saved if item["programme_id"] == 0)
    assert (overall["graduating"], overall["placed"], overall["median_fixed"]) == (5, 3, 800000)
    years = college.head.get("/api/institution/reports/summary").json()["years"]
    assert any(item["year"] == 2027 and item["nirf_marks"] == 32.0 for item in years)
    for fmt, magic in (("pdf", b"%PDF"), ("xlsx", b"PK")):
        download = college.head.get("/api/institution/reports/summary", params={"format": fmt})
        assert download.status_code == 200 and download.content.startswith(magic)
    # Earlier years from a spreadsheet: checked row by row.
    bad = college.head.post("/api/institution/reports/years", data={"text": "year,graduating,placed,higher_studies\n2025,100,90,20\n"})
    assert bad.status_code == 422 and "more than graduating" in bad.json()["errors"][0]
    good = college.head.post("/api/institution/reports/years",
                             data={"text": "year,programme,specialisation,graduating,placed,higher_studies,median_total\n2025,,,120,96,6,750000\n2024,MBA,Finance,40,30,2,700000\n"})
    assert good.json()["saved"] == 2
    assert {item["year"] for item in college.head.get("/api/institution/reports/summary").json()["years"]} >= {2024, 2025, 2027}


# ------------------------------------------------------------------ settings
def test_settings_weights_versions_staff_and_log():
    college = College()
    email = college.student(college.finance)
    practise(email, ats=82, tests=[70, 70], interviews=[64])
    head = college.head
    assert head.put("/api/institution/settings", json={"weights": {"resume": 50}}).status_code == 400   # no longer adds up to 100
    saved = head.put("/api/institution/settings", json={"weights": {"resume": 40, "tests": 25, "interviews": 25, "consistency": 10}}).json()
    assert saved["version"] == 1
    stored = campus_db.latest_scores(college.id)[email]
    assert stored["settings_version"] == 1 and stored["total"] == 69     # 32.8 + 17.5 + 16 + 2.5 (one active week)
    assert head.get("/api/institution/settings").json()["score"]["weights"]["resume"] == 40
    # Staff access: switch someone off and their access ends.
    dean = college.staff("dean")
    dean_row = next(item for item in head.get("/api/institution/settings").json()["staff"] if item["role"] == "dean")
    assert dean.get("/api/institution/overview").status_code == 200
    head.delete(f"/api/institution/settings/staff/{dean_row['id']}")
    assert dean.get("/api/institution/overview").status_code == 403
    head_row = next(item for item in head.get("/api/institution/settings").json()["staff"] if item["role"] == "head")
    assert head.delete(f"/api/institution/settings/staff/{head_row['id']}").status_code == 409     # keep one head
    assert head.post("/api/institution/settings/staff", json={"email": _email(), "role": "director"}).status_code == 400  # needs a programme
    assert head.post("/api/institution/settings/batches", json={"start_year": 2027, "end_year": 2026}).status_code == 400
    head.get(f"/api/institution/students/{college.member_id(email)}")
    head.get("/api/institution/students/export.xlsx")
    actions = [item["action"] for item in head.get("/api/institution/access-log").json()["items"]]
    assert "record_opened" in actions and "students_exported" in actions and "score_settings_changed" in actions


def test_pages_render_and_account_deletion_removes_college_rows():
    college = College()
    email = college.student(college.finance)
    member = college.member_id(email)
    for path in ("/institution/overview", "/institution/students", f"/institution/students/{member}", "/institution/follow-up",
                 "/institution/jobs", "/institution/reports", "/institution/settings"):
        page = college.head.get(path)
        assert page.status_code == 200 and "for institutions, by Kairoz" in page.text, path
    assert college.head.get("/institution", follow_redirects=False).headers["location"] == "/institution/overview"
    assert college.staff("staff").get("/institution", follow_redirects=False).headers["location"] == "/institution/follow-up"
    assert TestClient(app).get("/institution/overview", follow_redirects=False).headers["location"] == "/institution/login"
    client = college.students[email]
    assert client.get("/sharing").status_code == 200 and client.get("/readiness").status_code == 200
    assert client.get("/api/student/readiness").json()["level"] == "not_assessed"
    assert 'href="/sharing"' in client.get("/progress").text and 'href="/readiness"' in client.get("/progress").text
    college.head.post(f"/api/institution/students/{member}/notes", json={"note": "Call on Monday"})
    campus.compute_institution(college.id)
    ops_db.delete_user_rows(email)
    assert campus_db.member_by_email(college.id, email) is None
    assert campus_db.notes(college.id, email) == [] and email not in campus_db.latest_scores(college.id)
    assert campus_db.consent_history(college.id, email) == []


def test_nightly_run_happens_once_between_two_and_four():
    from zoneinfo import ZoneInfo

    two_thirty = datetime(2027, 1, 5, 2, 30, tzinfo=ZoneInfo("Asia/Kolkata")).timestamp()
    noon = datetime(2027, 1, 5, 12, 0, tzinfo=ZoneInfo("Asia/Kolkata")).timestamp()
    with db.connection() as conn:
        _q(conn, "DELETE FROM app_settings WHERE key = 'readiness_nightly'")
    assert not campus.run_nightly_once(noon)
    assert campus.run_nightly_once(two_thirty)
    assert not campus.run_nightly_once(two_thirty + 600)      # already done tonight
