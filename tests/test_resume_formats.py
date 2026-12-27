"""Two-column PDFs, scanned PDFs (OCR), resume autofill and the ATS weight balance."""
import shutil

import pytest
from fastapi.testclient import TestClient

from job_hunting_agent.ats import score_resume
from job_hunting_agent.ats_profiles import ROLE_PROFILES
from job_hunting_agent.db import user_profile
from job_hunting_agent.models import CandidateProfile
from job_hunting_agent.profile_extract import extract_profile_details
from job_hunting_agent.resume import parse_resume
from job_hunting_agent.web import _contact_email, app

from tests.resume_fixtures import (
    EMAIL, NAME, PHONE, scanned_pdf, single_column_docx, single_column_pdf_with_right_dates, two_column_pdf,
)

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract OCR is not installed")
PROFILE = CandidateProfile(target_roles=("Data Analyst",), skills=("Python", "SQL", "Power BI"), experience_years=1.5)


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    folder = tmp_path_factory.mktemp("resumes")
    interleaved = two_column_pdf(folder / "two_column.pdf")
    files = {
        "two_column": interleaved,
        "two_column_sequential": two_column_pdf(folder / "two_column_seq.pdf", interleaved=False),
        "single_dates": single_column_pdf_with_right_dates(folder / "single.pdf"),
        "docx": single_column_docx(folder / "resume.docx"),
    }
    if shutil.which("tesseract"):
        files["scanned"] = scanned_pdf(interleaved, folder / "scanned.pdf")
    return files


def test_two_column_pdf_is_read_column_by_column(files):
    resume = parse_resume(files["two_column"])
    assert resume.extraction_method == "columns"
    skills = resume.sections.get("skills", "")
    assert "Python, SQL, Pandas" in skills
    assert "dashboards" not in skills  # experience bullets no longer leak into the sidebar
    experience = resume.sections.get("experience", "")
    assert "Built 12 Power BI dashboards" in experience and "Automated monthly SQL reports" in experience
    assert resume.text.splitlines()[0].title() == NAME  # the name (largest text) comes first


def test_interleaved_and_sequential_two_column_pdfs_score_the_same(files):
    interleaved = score_resume(parse_resume(files["two_column"]), PROFILE)
    sequential = score_resume(parse_resume(files["two_column_sequential"]), PROFILE)
    assert abs(interleaved.score - sequential.score) <= 1
    assert interleaved.category_details["experience_projects"]["bullet_count"] >= 6
    assert any("two columns" in item for item in interleaved.improvements)


def test_single_column_with_right_aligned_dates_is_not_treated_as_columns(files):
    resume = parse_resume(files["single_dates"])
    assert resume.extraction_method == "text"
    assert "Senior Software Engineer, Infosys, Pune" in resume.text


@needs_tesseract
def test_scanned_pdf_is_read_with_ocr(files):
    resume = parse_resume(files["scanned"])
    assert resume.extraction_method == "ocr"
    details = extract_profile_details(resume)
    # The name is printed in capitals on this resume and is kept as written.
    assert details["email"] == EMAIL and details["phone"] == PHONE and details["name"] == NAME.upper()
    assert {"Python", "SQL", "Power BI"} <= set(resume.inferred_skills)


@needs_tesseract
def test_scanned_pdf_is_scored_with_a_warning_and_small_penalty(files):
    text_report = score_resume(parse_resume(files["two_column"]), PROFILE)
    scanned_report = score_resume(parse_resume(files["scanned"]), PROFILE)
    assert scanned_report.improvements[0].startswith("Your resume is a scanned image")
    assert 0 < text_report.score - scanned_report.score <= 6
    assert scanned_report.extraction_confidence < text_report.extraction_confidence


def test_scanned_pdf_without_ocr_gives_a_clear_message(files, tmp_path, monkeypatch):
    monkeypatch.setenv("JOB_AGENT_RESUME_OCR", "off")
    scanned = scanned_pdf(files["two_column"], tmp_path / "scan.pdf")
    with pytest.raises(ValueError, match="scanned image"):
        parse_resume(scanned)


def test_profile_details_from_each_format(files):
    for key in ("two_column", "docx"):
        details = extract_profile_details(parse_resume(files[key]))
        # Kept as written: capitals on the two-column PDF, title case in the Word file.
        assert details["name"] == (NAME.upper() if key == "two_column" else NAME), key
        assert details["email"] == EMAIL, key
        assert details["phone"] == PHONE, key
        assert "Python" in details["skills"], key
        assert not {"Name", "Email", "Phone", "Skills"} & set(details["missing"]), key


def test_formatting_share_is_smaller_than_content():
    for profile in ROLE_PROFILES:
        structure, keywords, evidence, writing = profile.category_weights
        assert sum(profile.category_weights) == 100
        assert structure <= 16, profile.key
        assert keywords + evidence >= 65, profile.key


def _client(email: str) -> TestClient:
    client = TestClient(app)
    otp = client.post("/api/auth/request-otp", data={"email": email}).json()["dev_otp"]
    assert client.post("/api/auth/verify", data={"email": email, "otp": otp}).status_code == 200
    return client


def test_extract_endpoint_fills_details_without_saving_the_resume(files):
    client = _client("extract-user@example.com")
    with open(files["two_column"], "rb") as handle:
        response = client.post("/api/resume/extract", files={"resume": ("resume.pdf", handle, "application/pdf")})
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == NAME.upper() and body["email"] == EMAIL and body["phone"] == PHONE
    assert "Data Analyst" in body["roles"]
    # Reading the file does not save it as the user's resume.
    assert user_profile("extract-user@example.com") is None
    assert client.post("/api/resume/extract", files={"resume": ("resume.exe", b"MZ", "application/octet-stream")}).status_code == 400
    assert client.post("/api/resume/extract").status_code == 400


def test_extract_endpoint_requires_sign_in(files):
    with open(files["docx"], "rb") as handle:
        response = TestClient(app).post("/api/resume/extract", files={"resume": ("r.docx", handle, "application/octet-stream")})
    assert response.status_code == 401


def test_roles_endpoint_returns_catalog_and_defaults():
    client = _client("roles-user@example.com")
    body = client.get("/api/roles").json()
    titles = {item["title"] for item in body["roles"]}
    assert {"Data Analyst", "Machine Learning Engineer", "Software Engineer"} <= titles
    assert len(body["defaults"]) >= 10 and set(body["defaults"]) <= titles


def test_dashboard_has_fill_choice_and_role_picker():
    page = _client("dash-form@example.com").get("/").text
    for marker in ('id="fill-auto"', 'id="fill-manual"', 'id="role-input"', 'role="combobox"', 'id="target_roles"', "profile_form.js"):
        assert marker in page, marker
    email_input = page.split('<input id="email"', 1)[1].split(">", 1)[0]
    assert "readonly" not in email_input and "required" in email_input


def test_contact_email_defaults_to_sign_in_email_and_validates():
    assert _contact_email("", "User@Example.com") == "user@example.com"
    assert _contact_email(" Work.Me@Company.in ", "user@example.com") == "work.me@company.in"
    with pytest.raises(Exception):
        _contact_email("not-an-email", "user@example.com")
