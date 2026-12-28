"""One job description gives skills, questions, a mock test, a mock interview and a tailored resume."""
import io
import uuid

from job_hunting_agent import db, web
from job_hunting_agent.job_prep import analyse, guess_company, guess_title, required_skills
from tests.test_web import authenticated_client

JD = """Company: Deloitte
Job Title: Business Analyst - Consulting
Location: Kolkata

About the role
You will support client engagements by conducting secondary research, building Excel models and preparing PowerPoint decks.
Requirements:
- MBA with 0-2 years of experience
- Strong Advanced Excel, PowerPoint and SQL
- Market sizing and competitive analysis
"""


def _client():
    email = f"jd.{uuid.uuid4().hex[:8]}@example.com"
    return email, authenticated_client(email)


def test_reading_and_matching_a_description():
    assert guess_title(JD) == "Business Analyst - Consulting" and guess_company(JD) == "Deloitte"
    assert {"Advanced Excel", "PowerPoint", "SQL", "Market Sizing", "Secondary Research"} <= set(required_skills(JD))
    result = analyse(JD, ["SQL"], "Did secondary research for a market report and built PowerPoint decks.")
    assert result["matched"] == ["Secondary Research", "SQL", "PowerPoint"] or set(result["matched"]) == {"Secondary Research", "SQL", "PowerPoint"}
    assert "Advanced Excel" in result["missing"] and 0 < result["match_percent"] < 100


def test_one_description_gives_all_results_without_entering_it_again(monkeypatch):
    email, client = _client()
    created = client.post("/api/job-descriptions", data={"text": JD})
    assert created.status_code == 200
    item = created.json()
    assert item["title"] == "Business Analyst - Consulting" and item["company"] == "Deloitte"
    assert item["analysis"]["required_count"] >= 5 and len(item["questions"]) >= 6
    assert any("Deloitte" in question for question in item["questions"])

    # Mock test and mock interview pick the same description by its job id.
    options = client.get("/api/mock-test/options").json()
    assert options["jobs"][0]["job_id"] == item["job_id"] and options["jobs"][0]["title"].endswith("(job description)")
    interview = client.get(f"/api/mock-interview/questions?job_id={item['job_id']}").json()
    assert interview["job"]["title"] == "Business Analyst - Consulting"
    assert any(group["topic"] == "area_consulting" for group in interview["groups"])
    test_job = web._mock_test_job(email, item["job_id"], None)
    assert test_job and test_job["portal"] == "jd"

    # Tailored resume: needs the student's resume, then builds from it.
    assert client.post(f"/api/job-descriptions/{item['id']}/resume").status_code == 409
    resume = web.DATA_DIR / f"jd-resume-{uuid.uuid4().hex[:6]}.txt"
    resume.write_text("Asha Roy\nasha@example.com | +91 90000 00000 | Kolkata\nSUMMARY\nMBA student.\n"
                      "EXPERIENCE\nIntern, Acme Consulting (May 2025 - Jul 2025)\n- Did secondary research and built PowerPoint decks.\n"
                      "SKILLS\nSQL, PowerPoint, Excel\nEDUCATION\nMBA, IIM Kolkata, 2026\n", encoding="utf-8")
    db.save_user_profile(email, {"profile": {"name": "Asha Roy", "email": email, "phone": "+91 90000 00000",
                                             "target_roles": ["Business Analyst"], "skills": ["SQL"], "locations": ["Kolkata"]},
                                 "search": {}, "application": {}}, resume_path=str(resume), resume_name=resume.name)
    monkeypatch.setattr(web, "_submit_document_task", lambda key, function, *args: function(*args) or True)
    started = client.post(f"/api/job-descriptions/{item['id']}/resume")
    assert started.status_code == 200
    listed = client.get("/api/job-descriptions").json()["items"][0]
    assert listed["resume"]["status"] == "ready", listed["resume"]
    download = client.get(f"/api/job-descriptions/{item['id']}/resume.docx")
    assert download.status_code == 200 and len(download.content) > 1000


def test_upload_word_file_and_privacy():
    from docx import Document

    _, client = _client()
    document = Document()
    for line in JD.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    uploaded = client.post("/api/job-descriptions", files={"file": ("deloitte.docx", buffer.getvalue(), "application/octet-stream")})
    assert uploaded.status_code == 200 and uploaded.json()["file_name"] == "deloitte.docx"
    assert client.post("/api/job-descriptions", data={"text": "too short"}).status_code == 400
    assert client.post("/api/job-descriptions", files={"file": ("a.exe", b"MZ", "application/octet-stream")}).status_code == 400

    _, other = _client()
    item_id = uploaded.json()["id"]
    assert other.get("/api/job-descriptions").json()["items"] == []
    assert other.delete(f"/api/job-descriptions/{item_id}").status_code == 404
    assert other.get(f"/api/job-descriptions/{item_id}/resume.pdf").status_code == 404
    assert web._mock_test_job("someone@example.com", uploaded.json()["job_id"], None) is None
    assert client.delete(f"/api/job-descriptions/{item_id}").status_code == 200


def test_dashboard_has_the_job_description_page():
    _, client = _client()
    page = client.get("/").text
    assert 'href="/#jd"' in page and 'data-view="jd"' in page and "jd.js" in page
    assert "Paste the company's job description. We'll tailor your resume and prepare interview questions and a mock test for this role." in page
