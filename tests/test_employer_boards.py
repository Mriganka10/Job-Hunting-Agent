"""Company career pages, honest source statuses and the per-source limit."""
from dataclasses import replace

from job_hunting_agent import employer_boards, http_client, source_health
from job_hunting_agent.agent import JobHuntingAgent
from job_hunting_agent.config import SearchConfig
from job_hunting_agent.employer_boards import EmployerBoardsAdapter
from job_hunting_agent.job_sources import ArbeitnowAdapter
from job_hunting_agent.models import CandidateProfile, JobLead
from job_hunting_agent.portals import SearchIntent


class _Response:
    def __init__(self, payload, status=200, text=""):
        self._payload, self.status_code, self.text = payload, status, text

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise http_client.requests.HTTPError(str(self.status_code))


GREENHOUSE = {"jobs": [
    {"title": "Machine Learning Engineer", "location": {"name": "Bengaluru, Karnataka, India"},
     "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/1", "updated_at": "2026-12-20T10:00:00Z",
     "content": "&lt;p&gt;0-2 years of experience. Python, TensorFlow, SQL.&lt;/p&gt;"},
    {"title": "Machine Learning Engineer", "location": {"name": "San Francisco, CA"},
     "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/2", "content": "Python"},
    {"title": "Account Executive", "location": {"name": "Bengaluru, India"},
     "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/3", "content": "Sales"},
]}
LEVER = [{"text": "ML Engineer", "categories": {"location": "Kolkata", "commitment": "Full-time"},
          "hostedUrl": "https://jobs.lever.co/beta/9", "descriptionPlain": "Freshers welcome. Python, scikit-learn.",
          "lists": [{"text": "Requirements", "content": "<li>0-1 years</li>"}], "createdAt": 1766000000000}]
ASHBY = {"jobs": [{"title": "AI Engineer", "location": "Remote", "secondaryLocations": [{"location": "India"}],
                   "jobUrl": "https://jobs.ashbyhq.com/gamma/5", "descriptionPlain": "Python, LLMs.", "isRemote": True}]}


def _fake_get(url, **kwargs):
    if "greenhouse" in url:
        return _Response(GREENHOUSE)
    if "lever" in url:
        return _Response(LEVER)
    if "ashbyhq" in url:
        return _Response(ASHBY)
    return _Response({}, status=404)


def test_career_pages_keep_matching_roles_in_the_chosen_places(monkeypatch):
    employer_boards.clear_cache()
    monkeypatch.setattr(http_client, "get", _fake_get)
    boards = (("greenhouse", "acme", "Acme"), ("lever", "beta", "Beta"), ("ashby", "gamma", "Gamma"), ("greenhouse", "gone", "Gone"))
    intent = SearchIntent(roles=("ML Engineer",), locations=("Bengaluru", "Kolkata"), skills=("Python",), experience_years=0.5)
    leads = EmployerBoardsAdapter(boards).search(intent, SearchConfig(), CandidateProfile())
    urls = {lead.url for lead in leads}
    # Remote roles open to India count too (remote is on by default).
    assert urls == {"https://job-boards.greenhouse.io/acme/jobs/1", "https://jobs.lever.co/beta/9", "https://jobs.ashbyhq.com/gamma/5"}
    greenhouse = next(lead for lead in leads if "greenhouse" in lead.url)
    assert greenhouse.company == "Acme" and "0-2 years of experience" in greenhouse.description and "<p>" not in greenhouse.description
    lever = next(lead for lead in leads if "lever" in lead.url)
    assert "0-1 years" in lever.description and lever.employment_type == "full-time"


def test_remote_roles_limited_to_another_country_are_left_out(monkeypatch):
    employer_boards.clear_cache()
    us_only = {"jobs": [{"title": "AI Engineer", "location": "Remote - United States", "jobUrl": "https://jobs.ashbyhq.com/delta/1",
                         "descriptionPlain": "Python", "isRemote": True}]}
    monkeypatch.setattr(http_client, "get", lambda url, **kwargs: _Response(us_only))
    intent = SearchIntent(roles=("AI Engineer",), locations=("Kolkata",), skills=("Python",), experience_years=1.0)
    assert EmployerBoardsAdapter((("ashby", "delta", "Delta"),)).search(intent, SearchConfig(), CandidateProfile()) == []


def test_boards_are_cached_between_searches(monkeypatch):
    employer_boards.clear_cache()
    calls = []
    monkeypatch.setattr(http_client, "get", lambda url, **kwargs: calls.append(url) or _fake_get(url))
    intent = SearchIntent(roles=("ML Engineer",), locations=("Kolkata",), skills=("Python",), experience_years=0.5)
    adapter_boards = (("lever", "beta", "Beta"),)
    EmployerBoardsAdapter(adapter_boards).search(intent, SearchConfig(), CandidateProfile())
    EmployerBoardsAdapter(adapter_boards).search(intent, SearchConfig(), CandidateProfile())
    assert len(calls) == 1


def test_arbeitnow_is_not_used_for_india_only_searches():
    adapter = ArbeitnowAdapter()
    intent = SearchIntent(roles=("Data Analyst",), locations=("Kolkata",), skills=("SQL",), experience_years=1.0)
    assert adapter.search(intent, SearchConfig(), CandidateProfile()) == []
    assert adapter.last_error.startswith("region:")
    assert source_health.classify("arbeitnow", 0.0, 0, adapter.last_error)[0] == "not_applicable"
    # A source that does not cover the places is not a failure of the run.
    assert source_health.run_health({"arbeitnow": {"status": "not_applicable"}, "linkedin": {"status": "ok"}}) == "ok"


def test_a_page_served_without_listings_is_reported_as_blocked():
    status, detail = source_health.classify("naukri", 0.0, 0, "blocked:listings load only in a browser")
    assert status == "blocked" and "browser" in detail


def test_per_source_limit_relaxes_when_other_sources_found_little(monkeypatch):
    from job_hunting_agent.config import AppConfig, ApplicationConfig, EmailConfig

    leads = [JobLead(portal="linkedin", title="Data Analyst", company=f"C{i}", location="Kolkata",
                     url=f"https://example.org/{i}", match_score=90 - i) for i in range(12)]
    leads.append(replace(leads[0], portal="careers", url="https://example.org/c", match_score=50))
    config = AppConfig(CandidateProfile(), SearchConfig(max_jobs_per_portal=4, portals=()), ApplicationConfig(), EmailConfig())
    agent = JobHuntingAgent(config)
    monkeypatch.setattr("job_hunting_agent.agent.rank_job_leads", lambda jobs, *a, **k: sorted(leads, key=lambda j: -j.match_score))
    monkeypatch.setattr("job_hunting_agent.agent.deduplicate_job_leads", lambda jobs: jobs)
    monkeypatch.setattr("job_hunting_agent.agent.validate_job_leads", lambda jobs, cfg: jobs)
    monkeypatch.setattr(agent, "_resume_for_search", lambda path, future: future.result()[0])
    monkeypatch.setattr(agent, "score", lambda path: (None, None))
    monkeypatch.setattr("job_hunting_agent.agent.build_search_intent", lambda resume, profile: SearchIntent(roles=("Data Analyst",), skills=(), locations=("Kolkata",)))
    _, _, shown = agent.search("resume.pdf")
    # Four per source first, then filled up to three times the limit from the best of the rest.
    assert len(shown) == 12
    assert sum(job.portal == "linkedin" for job in shown) == 11


def test_more_boards_can_be_added_from_the_environment(monkeypatch):
    from job_hunting_agent.employer_boards import configured_boards

    monkeypatch.setenv("JOB_AGENT_EMPLOYER_BOARDS", "greenhouse:acme:Acme Corp, lever:beta, bogus:x:Y, ashby:bad slug!:Z")
    boards = configured_boards()
    assert ("greenhouse", "acme", "Acme Corp") in boards and ("lever", "beta", "beta") in boards
    assert not any(board[0] == "bogus" or board[1] == "bad slug!" for board in boards)
