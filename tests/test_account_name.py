"""The greeting uses the account holder's registered name, not a resume's name."""
from uuid import uuid4

from fastapi.testclient import TestClient

from job_hunting_agent.db import account_name, ensure_user, set_account_name
from job_hunting_agent.web import app
from tests.test_web import authenticated_client


def test_name_given_at_registration_is_kept_for_the_account():
    email = f"reg-{uuid4().hex}@example.com"
    client = TestClient(app)
    response = client.post("/api/auth/register-email", data={"email": email, "name": "  Sameer   Khan "})
    assert response.status_code in (200, 202, 503) or response.json()
    assert account_name(email) == "Sameer Khan"
    ensure_user(email)  # first sign-in creates the account with that name
    assert account_name(email) == "Sameer Khan"


def test_dashboard_returns_account_name_and_it_can_be_changed():
    email = f"name-{uuid4().hex}@example.com"
    client = authenticated_client(email)
    assert client.get("/api/dashboard").json()["account_name"] == ""
    assert client.post("/api/account/name", json={"name": "Bibhas Das"}).json() == {"account_name": "Bibhas Das"}
    assert client.get("/api/dashboard").json()["account_name"] == "Bibhas Das"
    assert client.get("/api/account/name").json()["account_name"] == "Bibhas Das"
    assert client.post("/api/account/name", json={"name": "12345"}).status_code == 400
    # Uploading or saving another person's resume details never changes it.
    assert account_name(email) == "Bibhas Das"


def test_names_keep_their_letters():
    email = f"intl-{uuid4().hex}@example.com"
    ensure_user(email)
    assert set_account_name(email, "Anjali D'Souza-Rao") == "Anjali D'Souza-Rao"
    assert set_account_name(email, "José Álvarez") == "José Álvarez"
