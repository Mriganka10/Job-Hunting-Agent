"""Test defaults.

Production guardrails (rate limits, consent gate, background sender and
retention purge) are switched off for the general suite so unrelated tests do
not trip over each other's state. ``tests/test_guardrails.py`` turns each one
back on and tests it explicitly.
"""

import os

os.environ.setdefault("JOB_AGENT_RATE_LIMITS", "off")
os.environ.setdefault("JOB_AGENT_QUOTAS", "off")  # tests/test_quotas.py turns weekly quotas back on
os.environ.setdefault("JOB_AGENT_REQUIRE_CONSENT", "false")
os.environ.setdefault("JOB_AGENT_OUTBOX_SENDER", "off")
os.environ.setdefault("JOB_AGENT_RETENTION", "off")
os.environ.setdefault("JOB_AGENT_METRICS_FORMAT", "json")
os.environ.setdefault("JOB_AGENT_METRICS_LOG", "off")
# The portal starts locked to Kairoz in production; the general suite signs in many
# test emails, so it runs open and without the details form. tests/test_access.py
# switches both back on and tests them.
os.environ.setdefault("JOB_AGENT_ACCESS_DEFAULT", "open")
os.environ.setdefault("JOB_AGENT_REQUIRE_DETAILS", "off")
# Sample resumes belong to nobody; tests/test_campus.py checks the own-resume rule with it on.
os.environ.setdefault("JOB_AGENT_OWN_RESUME_ONLY", "off")

import pytest


@pytest.fixture
def isolated_db(monkeypatch, tmp_path):
    """A private SQLite database for tests that read deployment-wide totals."""
    from job_hunting_agent import db

    monkeypatch.setattr(db, "DATABASE_URL", f"sqlite:///{tmp_path / 'isolated.db'}")
    monkeypatch.setattr(db, "IS_POSTGRES", False)
    db.init_db()
    return tmp_path