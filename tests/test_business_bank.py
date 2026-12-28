"""Business-role mock-test questions: format, worked answers and topic choice."""
import math

from job_hunting_agent.mock_test import build_mock_test, is_technical, rank_topics
from job_hunting_agent.mock_test_business_bank import BUSINESS_TOPICS


def test_every_question_has_four_distinct_options_and_a_valid_answer():
    for topic, data in BUSINESS_TOPICS.items():
        assert len(data["questions"]) >= 8, topic
        for difficulty, question, options, answer, explanation in data["questions"]:
            assert difficulty in {"easy", "medium", "hard"}
            assert len(options) == 4 and len(set(options)) == 4, question
            assert 0 <= answer < 4 and question.strip() and explanation.strip()


def test_worked_answers_are_correct():
    assert 400 * 150 - 400 * 60 - 20_000 == 16_000            # café profit
    assert 500_000 / (250 - 150) == 5_000                     # break-even
    assert 10_000_000 / 4 * 0.20 / 10 == 50_000               # replacement cars
    assert 200_000 / 400 == 500 and 6_000 / 2_000 == 3        # CAC, LTV:CAC
    assert math.isclose(110 / 1.10 - 100, 0, abs_tol=1e-9)    # NPV
    assert (50 - 30 - 12) / 50 == 0.16                        # operating margin
    assert 1_000 - 300 + 100 == 800                           # equity value
    assert 21 / ((200 + 220) / 2) == 0.10                     # attrition
    assert round(math.sqrt(2 * 1_000 * 200 / 4)) == 316       # EOQ
    assert 60 / 10 == 6 and 60 / max(4, 6, 3) == 10           # turnover, bottleneck
    assert math.isclose((121 / 100) ** 0.5 - 1, 0.10)         # CAGR


def test_business_titles_and_job_areas_get_business_topics_without_code():
    for title, topic in (("Associate Consultant", "consulting"), ("Marketing Executive", "marketing"),
                         ("Financial Analyst", "finance"), ("HR Executive", "hr"),
                         ("Supply Chain Analyst", "operations"), ("Secondary Research Analyst", "research_methods")):
        ranked = rank_topics(title, title)
        assert ranked and ranked[0][0] == topic, title
        assert not is_technical(title, ranked), title
    # Data roles keep their technical topics.
    assert is_technical("Data Analyst", rank_topics("Data Analyst", "Data Analyst SQL"))
    test = build_mock_test(None, {"job_area": "Consulting", "target_roles": "", "skills": ""}, length="quick", allow_llm=False)
    assert any(question["topic"] == "consulting" for question in test["questions"])


def test_business_interviews_ask_area_questions_and_technical_ones_do_not_change():
    from job_hunting_agent.interview_questions import build_question_groups

    consulting = [group["topic"] for group in build_question_groups(("Associate Consultant",), ("Excel",), "entry")]
    assert consulting[1] == "area_consulting" and "business_judgment" in consulting
    assert not {"technical_judgment", "system_design", "quality_and_incidents"} & set(consulting)
    hr = [group["topic"] for group in build_question_groups(("Management Trainee",), (), "entry", "Human Resources")]
    assert "area_hr" in hr
    engineer = [group["topic"] for group in build_question_groups(("Data Engineer",), ("SQL",), "mid")]
    assert "technical_judgment" in engineer and not any(topic.startswith("area_") for topic in engineer)


def test_job_area_is_saved_and_its_roles_come_first():
    import uuid

    from job_hunting_agent.job_areas import AREA_NAMES, clean_area
    from job_hunting_agent.role_catalog import ROLE_CATALOG, catalog_payload
    from tests.test_web import authenticated_client

    assert {"Consulting", "Secondary Research", "Analytics", "Marketing", "Finance", "Human Resources", "Operations", "Other"} <= set(AREA_NAMES)
    assert clean_area("consulting") == "Consulting" and clean_area("Placement coordination") == "Placement coordination"
    catalog = {title.casefold() for title in ROLE_CATALOG}
    for title in ("Secondary Research Analyst", "Investment Banking Analyst", "Assistant Brand Manager", "HR Business Partner",
                  "Supply Chain Analyst", "Business Analytics Associate", "Market Research Analyst"):
        assert title.casefold() in catalog, title
    assert "Secondary Research Analyst" in catalog_payload()["areas"]["Secondary Research"]

    client = authenticated_client(f"area.{uuid.uuid4().hex[:8]}@example.com")
    page = client.get("/").text
    assert '<select id="job_area" name="job_area"' in page and '<option value="Other">Other</option>' in page


def test_added_worked_answers_are_correct():
    assert round(200 * 1.1 * 1.1) == 242 and 0.16 * (100 * 1.25) == 20     # growth, share
    assert 100 / 2_000 == 0.05 and 12_000 * 90 == 1_080_000               # conversion, price cut
    assert round(1_000 * 1.1 * 1.1) == 1_210 and 20 * 15 == 300            # compounding, P/E
    assert 3 / 4 == 0.75 and 50 * 4 + 40 == 240 and 460 / 500 == 0.92     # acceptance, reorder point, OTD
    assert round(7 / 8 * 0.90 * 0.95, 3) == 0.748 and (100 - 80) / 80 == 0.25
