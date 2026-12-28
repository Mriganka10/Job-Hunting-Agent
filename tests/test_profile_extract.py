""""Fill from my resume" copies each field exactly as the resume shows it."""
import pytest

from job_hunting_agent.profile_extract import extract_profile, extract_phone, extract_skills, _prepare
from tests.profile_corpus import TODAY, build_corpus
from tests.profile_corpus_heldout import build_heldout
from tests.profile_corpus_layouts import build_layouts


@pytest.fixture(scope="module")
def resumes(tmp_path_factory):
    folder = tmp_path_factory.mktemp("profile_resumes")
    return build_corpus(folder / "main") + build_heldout(folder / "heldout") + build_layouts(folder / "layouts")


FIELDS = ("name", "email", "phone", "skills", "experience_years", "linkedin", "naukri", "city")


def test_every_field_matches_the_resume(resumes):
    for path, expected in resumes:
        details = extract_profile(path, today=TODAY)
        for field in FIELDS:
            assert details[field] == expected[field], (path.name, field, details[field])
        assert details["roles"][: len(expected["roles"])] == expected["roles"], (path.name, details["roles"])
        assert details["missing"] == [], (path.name, details["missing"])


def test_missing_fields_are_empty_not_guessed(tmp_path):
    path = tmp_path / "bare.txt"
    path.write_text("Objective\nLooking for work in a good company.\n", encoding="utf-8")
    details = extract_profile(path, today=TODAY)
    assert details["name"] == "" and details["email"] == "" and details["phone"] == "" and details["skills"] == []
    assert details["experience_years"] is None and details["linkedin"] == "" and details["city"] == ""
    assert {"Name", "Email", "Phone", "Skills", "Experience"} <= set(details["missing"])


def test_phone_is_never_a_date_pin_code_or_id():
    lines = ["B.Tech 2019 - 2023", "CGPA 8.21", "PIN: 700091", "Aadhaar 1234 5678 9012", "Roll No 1234567890123"]
    assert extract_phone(lines) == ""
    assert extract_phone(["Mobile: +91-80171-23456", "Alt: 033 2345 6789"]) == "+91-80171-23456"
    assert extract_phone(["98300 12345 / 98765 43210"]) == "98300 12345"


def test_skill_labels_and_proficiency_are_dropped_but_items_keep_their_spelling():
    doc = _prepare("Skills\nProgramming Languages: Python (Advanced), C++, JavaScript\nTools | Git, VS Code\n"
                   "Spoken Languages: English, Hindi\n• Microsoft Excel - Expert\nEducation\nB.Tech", [])
    skills, source = extract_skills(doc)
    assert source == "section"
    assert skills == ["Python", "C++", "JavaScript", "Git", "VS Code", "Microsoft Excel"]


def test_city_beside_icon_labels_is_found_however_the_pdf_reader_splits_lines():
    # pypdf 6 gives "Email" / "LinkedIn" / "HOWRAH" on separate lines; pypdf 7
    # joins them into one line. Both must give the same city.
    from job_hunting_agent.profile_extract import _prepare, extract_city

    for contact in ("Email\nLinkedIn\nHOWRAH", "Email LinkedIn HOWRAH"):
        doc = _prepare(f"ROHAN DUTTA\n+91 8017654321 Phone\nrohan@example.com\n{contact}\nSKILLS\nJava", [])
        assert extract_city(doc, "ROHAN DUTTA") == "Howrah", contact
