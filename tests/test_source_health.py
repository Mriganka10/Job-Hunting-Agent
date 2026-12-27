"""A job source that could not be reached must never be reported as "no postings"."""
import time
from uuid import uuid4

import requests

from job_hunting_agent import http_client, source_health, web
from job_hunting_agent.agent import JobHuntingAgent
from job_hunting_agent.config import SearchConfig
from job_hunting_agent.db import record_run
from job_hunting_agent.job_sources import RemotiveAdapter
from job_hunting_agent.models import CandidateProfile
from job_hunting_agent.portals import SearchIntent
from tests.test_web import authenticated_client

INTENT = SearchIntent(("Data Scientist",), ("Python",), ("Kolkata",), 1.0)


def _classify_after(source: str, *outcomes, leads: int = 0, error: str = ""):
    source_health.clear()
    started = time.monotonic()
    host = source_health.SOURCE_HOSTS[source][0]
    for outcome in outcomes:
        source_health.record(f"https://www.{host}/x", outcome)
    return source_health.classify(source, started, leads, error)


def test_causes_are_told_apart():
    assert _classify_after("linkedin", 200) == ("empty", "")
    assert _classify_after("remotive", "cache") == ("empty", "")
    assert _classify_after("linkedin", 429) == ("rate_limited", "HTTP 429")
    assert _classify_after("linkedin", 999) == ("rate_limited", "HTTP 999")
    assert _classify_after("naukri", 406) == ("blocked", "HTTP 406")
    assert _classify_after("jsearch", 403) == ("auth", "HTTP 403")  # keyed source: the key or plan was refused
    assert _classify_after("himalayas", "ConnectionError") == ("unreachable", "ConnectionError")
    assert _classify_after("remotive", "ReadTimeout") == ("timeout", "ReadTimeout")
    assert _classify_after("arbeitnow", 500) == ("error", "HTTP 500")
    assert _classify_after("jobicy", error="KeyError") == ("error", "KeyError")
    assert _classify_after("remoteok") == ("skipped", "")
    assert _classify_after("linkedin", 429, leads=4) == ("ok", "")
    # Another source's failures do not leak in.
    assert _classify_after("linkedin", 200) == ("empty", "")


def test_outcomes_before_the_search_started_are_ignored():
    source_health.clear()
    source_health.record("https://www.linkedin.com/jobs", 429)
    assert source_health.classify("linkedin", time.monotonic() + 1, 0) == ("skipped", "")


def test_run_health():
    assert source_health.run_health({"a": {"status": "ok"}, "b": {"status": "disabled"}}) == "ok"
    assert source_health.run_health({"a": {"status": "empty"}, "b": {"status": "unreachable"}}) == "degraded"
    assert source_health.run_health({"a": {"status": "unreachable"}, "b": {"status": "rate_limited"}, "c": {"status": "disabled"}}) == "unreachable"


def test_http_client_records_errors_and_status_codes(monkeypatch):
    source_health.clear()
    started = time.monotonic()

    class Session:
        def get(self, url, **kwargs):
            if "remotive" in url:
                raise requests.ConnectionError("no route")
            return type("R", (), {"status_code": 429})()
    monkeypatch.setattr(http_client, "session", lambda: Session())
    try:
        http_client.get("https://remotive.com/api/remote-jobs")
    except requests.ConnectionError:
        pass
    http_client.get("https://www.linkedin.com/jobs-guest/x")
    assert source_health.outcomes("remotive", started) == ["ConnectionError"]
    assert source_health.outcomes("linkedin", started) == [429]


def test_unreachable_board_is_reported_as_unreachable_not_empty(monkeypatch):
    """Remotive swallows network errors; the stats must still say what happened."""
    http_client.clear_http_caches()
    source_health.clear()

    class Session:
        def get(self, url, **kwargs):
            raise requests.ConnectionError("offline")
    monkeypatch.setattr(http_client, "session", lambda: Session())
    agent = JobHuntingAgent.__new__(JobHuntingAgent)
    agent._source_stats = {}
    agent.config = type("C", (), {"search": SearchConfig(), "profile": CandidateProfile()})()
    adapter = RemotiveAdapter()
    adapter.deadline = time.monotonic() + 30
    assert agent._search_adapter(adapter, INTENT) == []
    stats = agent._source_stats["remotive"]
    assert stats["status"] == "unreachable" and stats["detail"] == "ConnectionError" and stats["leads"] == 0


def test_run_with_no_answering_source_points_to_previous_leads(monkeypatch):
    email = f"health-{uuid4().hex}@example.com"
    client = authenticated_client(email)
    old_id = record_run(email, {"generated_at": "2026-10-30T10:00:00", "jobs": [{"portal": "linkedin", "title": "Data Scientist"}], "ats_report": {}})

    class Agent:
        def __init__(self, config):
            self.timings = {"sources": {"linkedin": {"status": "unreachable", "detail": "ConnectionError", "leads": 0}},
                            "search_health": "unreachable"}

        def run(self, resume_path, build_documents=True):
            from job_hunting_agent.models import AtsReport
            return AtsReport(score=70, strengths=(), improvements=(), missing_keywords=()), [], [], {"status": "preparing"}
    monkeypatch.setattr(web, "JobHuntingAgent", Agent)
    monkeypatch.setattr(web, "_submit_document_task", lambda *a, **k: None)
    config = web._config_from_snapshot({"profile": {"target_roles": ["Data Scientist"], "locations": ["Kolkata"]}})
    result = web.run_agent("resume.pdf", config, user_email=email)
    assert result["previous_leads"] == {"run_id": old_id, "generated_at": "2026-10-30T10:00:00", "count": 1}

    response = client.get(f"/api/runs/{old_id}")
    assert response.status_code == 200 and response.json()["run"]["payload"]["jobs"][0]["title"] == "Data Scientist"
    assert authenticated_client(f"other-{uuid4().hex}@example.com").get(f"/api/runs/{old_id}").status_code == 404
