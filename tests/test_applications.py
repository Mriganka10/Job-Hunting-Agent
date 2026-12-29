"""Cover letters from the job-specific resume (PDF too), and the student's applications."""
import uuid

from job_hunting_agent import ai_store, ai_writing, approvals, db, llm_client, ops_db, prep_db, web
from job_hunting_agent.ats import score_resume
from job_hunting_agent.models import CandidateProfile, JobLead
from job_hunting_agent.resume import parse_resume
from job_hunting_agent.resume_builder import tailored_resume_text
from tests.test_web import authenticated_client

CV = ("Riya Sen\nKolkata, India | riya@example.com\n\nSUMMARY\nData analyst with 2 years of experience.\n\n"
      "EXPERIENCE\nData Analyst, Acme Retail | Kolkata | 2023 - Present\n- Built Power BI dashboards used by 40 store managers\n"
      "- Wrote SQL queries that cut weekly reporting time by 30%\n\nSKILLS\nSQL, Power BI, Excel, Python\n\nEDUCATION\nB.Com, University of Calcutta, 2022\n")


def _email():
    return f"apply.{uuid.uuid4().hex[:8]}@example.com"


def test_tailored_resume_text_matches_the_job_resume(tmp_path):
    path = tmp_path / "cv.txt"
    path.write_text(CV)
    resume = parse_resume(str(path))
    report = score_resume(resume, CandidateProfile(target_roles=("Data Analyst",)))
    job = JobLead(portal="linkedin", title="Business Intelligence Analyst", company="Shop", location="Kolkata", url="https://x/1",
                  description="Power BI dashboards and SQL reporting for retail.")
    text = tailored_resume_text(resume, report, CandidateProfile(target_roles=("Data Analyst",)), job)
    assert "Power BI dashboards used by 40 store managers" in text and "EXPERIENCE" in text.upper()


def test_cover_letter_uses_the_job_resume_template_sign_off_and_pdf(monkeypatch):
    email = _email()
    client = authenticated_client(email)
    db.record_run(email, {"generated_at": "2026-12-28T10:00:00", "ats_report": {"score": 70}, "jobs": [], "applications": [],
                          "improved_resume": {"_resume_snapshot": {"text": CV}}})
    jd = client.post("/api/job-descriptions", data={"text": "BI Analyst at Shop. Build Power BI dashboards and SQL reports for retail teams across Kolkata, "
                                                     "work with store managers on weekly KPIs and automate reporting with Python.",
                                                     "company": "Shop", "title": "BI Analyst"}).json()
    client.post("/api/ai-consent", json={"given": True})
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(web, "_tailored_resume_text_for", lambda *a: "JOB RESUME: Built Power BI dashboards used by 40 store managers.")
    seen = {}

    def fake(feature, **kwargs):
        seen.update(kwargs["data"], prompt=kwargs["instructions"])
        return {"requirements": [], "subject_line": "BI Analyst", "gaps": [], "questions_for_candidate": [],
                "cover_letter": "Dear Hiring Manager,\n\nI built Power BI dashboards used by 40 store managers.\n\nThank you for your time and consideration.\n\nRegards,\nSomeone Else"}

    monkeypatch.setattr(llm_client, "call_json", fake)
    letter = client.post("/api/cover-letters", json={"job_id": jd["job_id"]}).json()
    assert seen["cv"].startswith("JOB RESUME") and "LAYOUT (follow this template)" in seen["prompt"]
    assert letter["based_on"] == "tailored"
    body = letter["cover_letter"]
    assert "Someone Else" not in body and "Regards," in body and body.rstrip().endswith(email)
    assert "Kolkata, India" in body  # the city in the CV header
    pdf = client.post("/api/cover-letters/download", json={"text": body + "\nEdited.", "job_id": jd["job_id"], "format": "pdf"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and "pdf" in pdf.headers["content-disposition"]
    assert ai_store.result(email, "cover_letter", jd["job_id"])["cover_letter"].endswith("Edited.")  # the edited version is kept


def test_sign_off_is_built_from_real_details_only():
    assert ai_writing.sign_off({"name": "Riya Sen", "city": "Kolkata", "phone": "", "email": "r@x.com", "linkedin": ""}) == "Regards,\nRiya Sen\nKolkata, India\nr@x.com"
    assert ai_writing._strip_sign_off("Para.\n\nThank you.\n\nRegards,\nX\n") == "Para.\n\nThank you."


def test_students_see_what_they_applied_to(monkeypatch):
    email = _email()
    client = authenticated_client(email)
    job = {"portal": "linkedin", "source_id": "j1", "title": "Data Analyst", "company": "Acme", "location": "Kolkata", "url": "https://jobs.example/j1"}
    run_id = db.record_run(email, {"generated_at": "2026-12-28T10:00:00", "ats_report": {"score": 70}, "jobs": [job], "applications": []})
    assert client.get("/api/applications").json()["items"] == []
    listed = client.post("/api/applications", json={"job_id": "linkedin:j1", "run_id": run_id}).json()["items"]
    assert listed[0]["role"] == "Data Analyst" and listed[0]["via"] == "portal" and listed[0]["job_url"] == "https://jobs.example/j1"
    client.post("/api/applications", json={"job_id": "linkedin:j1", "run_id": run_id})
    assert len(client.get("/api/applications").json()["items"]) == 1  # once per job
    assert client.get("/api/progress/summary").json()["outcomes"]["counts"]["application"]["total"] == 1
    assert client.delete("/api/applications", params={"job_id": "linkedin:j1"}).json()["items"] == []
    page = client.get("/").text
    assert 'id="applied-list"' in page


def test_sent_email_applications_attach_the_job_resume_and_letter_and_are_recorded(monkeypatch, tmp_path):
    email = _email()
    pdf = tmp_path / "tailored.pdf"
    pdf.write_bytes(b"%PDF-1.4 tailored")
    run_id = db.record_run(email, {"generated_at": "2026-12-28T10:00:00", "ats_report": {"score": 70}, "applications": [],
                                   "jobs": [{"portal": "naukri", "source_id": "n1", "title": "Data Analyst", "company": "Acme"}],
                                   "improved_resume": {"tailored_resumes": [{"job_id": "naukri:n1", "pdf_path": str(pdf)}]}})
    ai_store.save_result(email, "cover_letter", "naukri:n1", {"cover_letter": "Dear Hiring Manager,\n\nHello.\n\nRegards,\nRiya"})
    item_id = ops_db.outbox_add(email, run_id=run_id, job_key="naukri:n1", portal="naukri", title="Data Analyst", company="Acme",
                                job_url="https://naukri.example/n1", recipient="hr@acme.example", subject="Application", body="Hello")
    item = ops_db.outbox_item(email, item_id)
    files = approvals.application_attachments(item)
    assert [name for name, _, _ in files] == ["Resume-Acme.pdf", "Cover-Letter-Acme.pdf"]
    assert files[0][1] == b"%PDF-1.4 tailored" and files[1][1].startswith(b"%PDF")
    ops_db.outbox_transition(email, item_id, ("pending_approval",), "scheduled", send_after=0)
    monkeypatch.setattr(approvals, "deliver", lambda item: "msg-1")
    approvals.send_due(limit=50)
    applied = prep_db.applications(email)
    assert applied and applied[0]["applied_via"] == "email" and applied[0]["job_id"] == "naukri:n1"


def test_job_card_cover_letter_file_is_written_once_from_the_job_resume(monkeypatch):
    email = _email()
    client = authenticated_client(email)
    db.record_run(email, {"generated_at": "2026-12-28T10:00:00", "ats_report": {"score": 70}, "jobs": [], "applications": [],
                          "improved_resume": {"_resume_snapshot": {"text": CV}}})
    jd = client.post("/api/job-descriptions", data={"text": "BI Analyst at Shop. Build Power BI dashboards and SQL reports for retail teams across Kolkata, "
                                                     "work with store managers on weekly KPIs and automate reporting with Python.",
                                                     "company": "Shop", "title": "BI Analyst"}).json()
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(web, "_tailored_resume_text_for", lambda *a: "JOB RESUME: Built Power BI dashboards used by 40 store managers.")
    calls = []

    def fake(feature, **kwargs):
        calls.append(feature)
        return {"requirements": [], "subject_line": "BI Analyst", "gaps": [], "questions_for_candidate": [],
                "cover_letter": "Dear Hiring Manager,\n\nI built Power BI dashboards used by 40 store managers.\n\nRegards,\nRiya"}

    monkeypatch.setattr(llm_client, "call_json", fake)
    # Without the student's permission nothing is sent.
    assert client.get("/api/cover-letters/file", params={"job_id": jd["job_id"], "format": "pdf"}).status_code == 428
    client.post("/api/ai-consent", json={"given": True})
    pdf = client.get("/api/cover-letters/file", params={"job_id": jd["job_id"], "format": "pdf"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["content-disposition"].endswith('cover-letter.pdf"')
    docx = client.get("/api/cover-letters/file", params={"job_id": jd["job_id"], "format": "docx"})
    assert docx.status_code == 200 and docx.content.startswith(b"PK")
    assert len([c for c in calls if c == "cover_letter"]) == 1  # the second file reuses the saved letter
