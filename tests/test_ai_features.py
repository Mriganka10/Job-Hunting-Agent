"""AI features with a fake OpenAI / Perplexity: model settings, consent, checks on every output."""
import json
import uuid

from job_hunting_agent import ai_practice, ai_search, ai_store, ai_writing, db, llm_client, ops_db
from job_hunting_agent.models import CandidateProfile, Resume
from job_hunting_agent.portals import SearchIntent, build_search_intent
from tests.test_web import authenticated_client

CV = ("Sameer Kumar. Led research and analytics teams at Evalueserve for global investment banks. "
      "Automation initiatives delivered a 37% improvement in process efficiency and 480 hours of annual savings. "
      "Trained over 60 candidates in Generative AI and Microsoft Copilot. Skills: Python, SQL, Power Automate.")
JD = ("AI Enablement Lead at Acme. Drive AI adoption across business teams, run training programmes, build automation "
      "proofs of concept and manage stakeholders. 10+ years of experience. Power BI is a plus.")


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def _email():
    return f"ai.{uuid.uuid4().hex[:8]}@example.com"


# ------------------------------------------------------------------ the shared AI layer
def test_gpt6_luna_gets_reasoning_effort_and_room_to_think(monkeypatch):
    sent = []
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.delenv("JOB_AGENT_LLM_MODEL", raising=False)
    monkeypatch.setattr(llm_client.http_client, "post", lambda url, **k: sent.append(k["json"]) or _Response(
        {"output": [{"type": "web_search_call"}, {"type": "message", "content": [{"type": "output_text", "text": "{\"ok\": true}",
                     "annotations": [{"type": "url_citation", "url": "https://example.org/a"}]}]}],
         "usage": {"input_tokens": 10, "output_tokens": 20}}))
    sources = []
    assert llm_client.call_json("t", instructions="x", data={}, schema={"type": "object"}, schema_name="t", max_output_tokens=500,
                                tools=[{"type": "web_search"}], max_tool_calls=2, sources_out=sources) == {"ok": True}
    body = sent[-1]
    assert body["model"] == "gpt-6-luna" and body["reasoning"] == {"effort": "low"}
    assert body["max_output_tokens"] == 4500 and body["tools"] == [{"type": "web_search"}] and body["max_tool_calls"] == 2
    assert sources == ["https://example.org/a"]
    # A group can use its own model; older non-reasoning models get no reasoning setting.
    monkeypatch.setenv("JOB_AGENT_RESUME_LLM_MODEL", "gpt-4o-mini")
    llm_client.call_json("t", instructions="x", data={}, schema={"type": "object"}, schema_name="t", group="resume")
    assert sent[-1]["model"] == "gpt-4o-mini" and "reasoning" not in sent[-1]
    assert llm_client.cost_usd(1_000_000, 1_000_000, 1) == 0.61  # luna prices + one web search


def test_cut_off_answers_fall_back_instead_of_breaking(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(llm_client.http_client, "post", lambda *a, **k: _Response(
        {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}, "output": [], "usage": {}}))
    assert llm_client.call_json("t", instructions="x", data={}, schema={"type": "object"}, schema_name="t") is None


def test_personal_ai_needs_the_students_consent(monkeypatch):
    calls = []
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(llm_client, "ALLOW_ANONYMOUS", False)
    monkeypatch.setattr(llm_client.http_client, "post", lambda *a, **k: calls.append(1) or _Response({"output_text": "{}", "usage": {}}))
    email = _email()
    db.ensure_user(email)
    ask = lambda: llm_client.call_json("t", instructions="x", data={}, schema={"type": "object"}, schema_name="t", personal=True, user_email=email)  # noqa: E731
    assert ask() is None and not calls
    ops_db.set_ai_consent(email, True)
    assert ask() == {} and calls
    ops_db.set_ai_consent(email, False)
    assert not llm_client.consent_allows(email)
    assert llm_client.call_json("t", instructions="x", data={}, schema={"type": "object"}, schema_name="t", personal=True) is None  # nobody


# ------------------------------------------------------------------ job search
def test_ai_titles_are_checked_for_level_and_family():
    fresher = SearchIntent(roles=("Data Analyst",), skills=("SQL",), locations=("Kolkata",), experience_years=0.5)
    assert ai_search.checked_titles(["MIS Analyst", "Senior Data Analyst", "Head of Analytics", "Data Scientist", "Graphic Designer", "Data Analyst"], fresher) == ["MIS Analyst"]


def test_ai_titles_join_the_search(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(llm_client, "call_json", lambda *a, **k: {"titles": ["Business Intelligence Associate", "Director of Data"]})
    resume = Resume(path="r", text="", inferred_skills=("SQL",), inferred_roles=("Data Analyst",), sections={})
    intent = build_search_intent(resume, CandidateProfile(target_roles=("Data Analyst",), skills=("SQL",), locations=("Kolkata",), experience_years=1))
    expanded = ai_search.expand_titles(intent)
    assert "Business Intelligence Associate" in expanded.query_roles[:4] and "Director of Data" not in expanded.query_roles


def test_web_search_keeps_only_employer_sites(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    jobs = [
        {"title": "Data Analyst", "company": "Acme", "location": "Kolkata", "url": "https://boards.greenhouse.io/acme/jobs/1",
         "experience": "0-2 years", "summary": "SQL and Power BI dashboards.", "posted": "3 days ago"},
        {"title": "Data Analyst", "company": "X", "location": "Kolkata", "url": "https://www.naukri.com/job/1", "experience": "", "summary": "", "posted": ""},
        {"title": "Data Analyst", "company": "Y", "location": "Kolkata", "url": "http://insecure.example/1", "experience": "", "summary": "", "posted": ""},
    ]
    monkeypatch.setattr(llm_client, "call_json", lambda *a, **k: {"jobs": jobs})
    intent = SearchIntent(roles=(f"Data Analyst {uuid.uuid4().hex[:4]}",), skills=("SQL",), locations=("Kolkata",), experience_years=1)
    leads = ai_search.web_search_jobs(intent)
    assert [lead.company for lead in leads] == ["Acme"]
    assert leads[0].portal == "web" and "Experience required: 0-2 years" in leads[0].description


def _job(title, company, url):
    return {"title": title, "company": company, "location": "Kolkata", "url": url, "experience": "0-2 years", "summary": "SQL.", "posted": ""}


def test_openai_and_perplexity_job_searches_are_merged(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setenv("JOB_AGENT_PERPLEXITY_API_KEY", "p")
    openai_jobs = [_job("Data Analyst", "Acme", "https://boards.greenhouse.io/acme/jobs/1"),
                   _job("BI Analyst", "Beta", "https://jobs.lever.co/beta/2")]
    perplexity_jobs = [_job("Data Analyst", "Acme", "https://boards.greenhouse.io/acme/jobs/1/"),   # same link
                       _job("data analyst", "ACME", "https://acme.example/careers/9"),              # same job, other link
                       _job("Reporting Analyst", "Gamma", "https://jobs.ashbyhq.com/gamma/3"),
                       _job("Data Analyst", "Delta", "https://www.naukri.com/job/4")]                 # job board: dropped
    posts = []
    monkeypatch.setattr(llm_client, "call_json", lambda *a, **k: {"jobs": openai_jobs})
    monkeypatch.setattr(ai_search.http_client, "post", lambda url, **k: posts.append(k["json"]) or _Response({
        "output_text": json.dumps({"jobs": perplexity_jobs}), "usage": {"input_tokens": 80, "output_tokens": 60, "cost": {"total_cost": 0.004}}}))
    intent = SearchIntent(roles=(f"Data Analyst {uuid.uuid4().hex[:4]}",), skills=("SQL",), locations=("Kolkata",), experience_years=1)
    leads = ai_search.web_search_jobs(intent)
    assert [lead.company for lead in leads] == ["Acme", "Beta", "Gamma"]   # taking turns, duplicates dropped
    assert {lead.source_metadata["search_provider"] for lead in leads} == {"openai", "perplexity"}
    assert all(lead.portal == "web" and lead.source_metadata["found_by"] == "web" for lead in leads)
    assert "Naukri" in posts[0]["input"] and "Kolkata" in posts[0]["input"]   # same rules and search data
    # Cached for 6 hours: a second student with the same search costs no call.
    ai_search.web_search_jobs(intent)
    assert len(posts) == 1


def test_one_job_search_provider_failing_keeps_the_other(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setenv("JOB_AGENT_PERPLEXITY_API_KEY", "p")
    monkeypatch.setattr(llm_client, "call_json", lambda *a, **k: {"jobs": [_job("Data Analyst", "Acme", "https://boards.greenhouse.io/acme/jobs/7")]})

    def down(url, **k):
        raise ai_search.requests.ConnectionError("down")
    monkeypatch.setattr(ai_search.http_client, "post", down)
    intent = SearchIntent(roles=(f"Data Analyst {uuid.uuid4().hex[:4]}",), skills=("SQL",), locations=("Kolkata",), experience_years=1)
    assert [lead.company for lead in ai_search.web_search_jobs(intent)] == ["Acme"]
    # Perplexity alone (no OpenAI key) still searches; its own switch turns it off.
    monkeypatch.delenv("JOB_AGENT_LLM_API_KEY")
    assert ai_search.job_search_providers() == ["perplexity"]
    monkeypatch.setenv("JOB_AGENT_PERPLEXITY_JOB_SEARCH", "off")
    assert ai_search.job_search_providers() == []


def test_company_research_from_perplexity_is_cached(monkeypatch):
    calls = []
    company = f"Acme {uuid.uuid4().hex[:6]}"
    monkeypatch.setenv("JOB_AGENT_PERPLEXITY_API_KEY", "p")
    monkeypatch.setattr(ai_search.http_client, "post", lambda url, **k: calls.append((url, k["json"])) or _Response({
        "output_text": 'Here you go: {"summary": "Acme makes analytics software.", "recent_news": ["Opened a Kolkata office (Nov 2026)"], '
                       '"funding": "Series B", "products": ["Acme BI"], "leadership": ["Jane Doe, CEO"], "hiring_trends": ["Growing data teams"], '
                       '"talking_points": ["Kolkata expansion"]}',
        "citations": ["https://acme.example/news"], "usage": {"input_tokens": 100, "output_tokens": 50, "cost": {"total_cost": 0.006}}}))
    first = ai_search.company_research(company, "Data Analyst", "Kolkata")
    again = ai_search.company_research(company + " Pvt Ltd")
    assert first["provider"] == "perplexity" and first["research"]["funding"] == "Series B"
    assert first["sources"] == ["https://acme.example/news"] and len(calls) == 1 and again["company"] == company
    assert calls[0][0] == "https://api.perplexity.ai/v1/agent" and calls[0][1]["preset"] == "low"


# ------------------------------------------------------------------ writing
def test_checks_catch_invented_numbers_names_and_cliches():
    assert ai_writing.unsupported_numbers("Saved 480 hours and 37% effort for 75 people.", CV) == ["75"]
    assert ai_writing.unsupported_names("Built dashboards in Tableau at Evalueserve.", CV) == ["Tableau"]
    assert ai_writing.cliches("I am passionate about AI") == ["passionate"]


def test_bullet_rewrites_that_add_facts_are_dropped(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(llm_client, "ALLOW_ANONYMOUS", True)
    monkeypatch.setattr(llm_client, "call_json", lambda *a, **k: {"bullets": [
        {"index": 0, "text": "Led automation that improved process efficiency by 37%."},
        {"index": 1, "text": "Trained 90 candidates in Tableau."}]})
    bullets = ["Automation improved process efficiency by 37%", "Trained over 60 candidates in Generative AI"]
    assert ai_writing.improve_bullets(bullets, job_title="AI Lead", job_text=JD, resume_text=CV) == [
        "Led automation that improved process efficiency by 37%.", bullets[1]]


def test_cover_letter_flow(monkeypatch):
    email = _email()
    client = authenticated_client(email)
    db.record_run(email, {"generated_at": "2026-12-28T10:00:00", "ats_report": {"score": 70}, "jobs": [], "applications": [],
                          "improved_resume": {"_resume_snapshot": {"text": CV}}})
    jd = client.post("/api/job-descriptions", data={"text": JD, "company": "Acme", "title": "AI Enablement Lead"}).json()
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    seen = {}

    def fake(feature, **kwargs):
        seen.update(feature=feature, data=kwargs["data"], personal=kwargs.get("personal"))
        return {"requirements": [{"requirement": "AI training", "evidence": "Trained over 60 candidates", "match": "strong"},
                                 {"requirement": "Power BI", "evidence": "", "match": "none"}],
                "subject_line": "AI Enablement Lead application",
                "cover_letter": "Dear Hiring Manager,\n\nI am passionate about AI adoption. At Evalueserve I saved 480 hours and 500 more. " + "word " * 210,
                "gaps": ["The job asks for Power BI, but your CV doesn't mention it"], "questions_for_candidate": ["How many people were in your team?"]}

    monkeypatch.setattr(llm_client, "call_json", fake)
    body = {"job_id": jd["job_id"], "tone": "friendly", "candidate_notes": "Team of 8."}
    assert client.post("/api/cover-letters", json=body).status_code == 428  # no AI consent yet
    client.post("/api/ai-consent", json={"given": True})
    letter = client.post("/api/cover-letters", json=body).json()
    assert seen["feature"] == "cover_letter" and seen["personal"] and "480 hours" in seen["data"]["cv"]
    assert seen["data"]["tone"] == "friendly" and seen["data"]["candidate_notes"] == "Team of 8."
    assert any("500" in check for check in letter["checks"]) and any("passionate" in check for check in letter["checks"])
    assert letter["requirements"][1]["match"] == "none" and letter["gaps"] and letter["questions"]
    assert client.get("/api/cover-letters", params={"job_id": jd["job_id"]}).json()["letter"]["subject_line"] == "AI Enablement Lead application"
    word = client.post("/api/cover-letters/download", json={"text": letter["cover_letter"], "company": "Acme"})
    assert word.status_code == 200 and word.content[:2] == b"PK"
    assert client.post("/api/account/delete", json={"confirm_email": email}).status_code == 200
    assert ai_store.result(email, "cover_letter", jd["job_id"]) is None


# ------------------------------------------------------------------ practice
def test_mock_test_review_and_coach(monkeypatch):
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    monkeypatch.setattr(llm_client, "ALLOW_ANONYMOUS", True)
    monkeypatch.setattr(llm_client, "call_json", lambda feature, **k: {
        "mock_test_review": {"summary": "Good on SQL, revise joins.", "mistakes": [{"number": 2, "why": "LEFT JOIN keeps all rows.", "concept": "Joins"}],
                             "study_plan": [{"day": 1, "focus": "Joins", "task": "Solve 10 join questions."}], "next_step": "Retake in a week."},
        "progress_coach": {"headline": "Steady progress.", "going_well": ["Resume score up 16 points"],
                           "focus_areas": [{"area": "Mock interviews", "why": "None taken yet."}], "plan": [{"day": 1, "task": "Take a mock interview."}]},
        "interview_questions": {"questions": ["How would you design a KPI dashboard for the sales team?", "too short", "Tell me about a time you cleaned messy data?"]},
    }[feature])
    record = {"job_title": "Data Analyst", "scorecard": {"correct": 1, "total": 2, "percent": 50, "review": [
        {"number": 2, "topic_label": "SQL", "question": "Which join keeps all left rows?", "options": ["INNER", "LEFT"], "selected_index": 0, "correct_index": 1, "status": "incorrect"}]}}
    review = ai_practice.mock_test_review(record)
    assert review["mistakes"][0]["concept"] == "Joins" and review["study_plan"][0]["day"] == 1
    assert ai_practice.progress_coach({"completion": {"percent": 80}})["focus_areas"][0]["area"] == "Mock interviews"
    focus = {"title": f"Data Analyst {uuid.uuid4().hex[:4]}", "company": "Acme", "responsibilities": ["Build dashboards"], "skills": ["SQL"], "gaps": []}
    assert ai_practice.job_interview_questions(focus, "junior") == [
        "How would you design a KPI dashboard for the sales team?", "Tell me about a time you cleaned messy data?"]


def test_coach_endpoint_needs_consent_and_saves_one_note_a_day(monkeypatch):
    email = _email()
    client = authenticated_client(email)
    monkeypatch.setenv("JOB_AGENT_LLM_API_KEY", "k")
    calls = []
    monkeypatch.setattr(llm_client, "call_json", lambda feature, **k: calls.append(feature) or {
        "headline": "Start with a mock test.", "going_well": [], "focus_areas": [], "plan": []})
    assert client.get("/api/progress/coach").status_code == 428
    client.post("/api/ai-consent", json={"given": True})
    assert client.get("/api/progress/coach").json()["headline"] == "Start with a mock test."
    assert client.get("/api/progress/coach").json()["headline"] and calls == ["progress_coach"]
    assert client.get("/api/ai-consent").json()["given"] is True
