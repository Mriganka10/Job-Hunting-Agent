"""Pages stay tied to the account they were opened for, and are never cached."""
import uuid

from tests.test_web import authenticated_client


def test_request_from_a_page_opened_for_another_account_is_refused():
    client = authenticated_client(f"second.{uuid.uuid4().hex[:8]}@example.com")
    response = client.get("/api/dashboard", headers={"X-JHA-Account": "first.user@example.com"})
    assert response.status_code == 409
    assert response.headers["X-JHA-Account-Changed"] == "1"
    # The same page for the signed-in account works, whatever the letter case.
    own = client.get("/api/account/name").json()["email"]
    assert client.get("/api/dashboard", headers={"X-JHA-Account": own.upper()}).status_code == 200
    # Writes are refused too, so one person's form never lands in another's account.
    refused = client.post("/api/account/name", json={"name": "First User"}, headers={"X-JHA-Account": "first.user@example.com"})
    assert refused.status_code == 409
    assert client.get("/api/account/name").json()["account_name"] == ""


def test_signed_in_pages_and_data_are_not_stored_by_browsers_or_proxies():
    client = authenticated_client("cache.user@example.com")
    for path in ("/", "/api/dashboard", "/privacy"):
        response = client.get(path)
        assert response.headers["Cache-Control"] == "no-store", path
        assert "Cookie" in response.headers["Vary"], path
    # Shared, non-personal catalogs keep their own caching.
    assert "max-age" in client.get("/api/roles").headers["Cache-Control"]


def test_pages_name_their_account_and_load_the_guard():
    client = authenticated_client("guard.user@example.com")
    page = client.get("/").text
    assert 'data-jha-account="guard.user@example.com"' in page and "account_guard.js" in page
    studio = client.get("/mock-test").text
    assert 'data-jha-account="guard.user@example.com"' in studio and "account_guard.js" in studio


def test_sidebar_offers_to_add_a_missing_name_and_shows_it_once_saved():
    client = authenticated_client(f"sidebar.{uuid.uuid4().hex[:8]}@example.com")
    page = client.get("/").text
    assert 'id="sidebar-add-name"' in page and 'id="greeting-add-name"' in page
    assert "Shown on your dashboard" not in page
    client.post("/api/account/name", json={"name": "Meera Iyer"})
    page = client.get("/").text
    assert '<b class="user-name" id="sidebar-name">Meera Iyer</b>' in page and 'id="sidebar-add-name"' not in page