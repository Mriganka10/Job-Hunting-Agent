"""Locations: Indian cities by state, Anywhere in India, Remote and abroad."""
from job_hunting_agent import locations as L
from job_hunting_agent.portals import _linkedin_location, _location_fit, _naukri_search_url
from job_hunting_agent.config import SearchConfig


def test_catalog_covers_every_state_union_territory_and_country():
    assert len(L.INDIA) == 36  # 28 states + 8 union territories
    places = L.catalog()
    states = {place.region for place in places if place.kind == "state"} | {
        place.region for place in places if place.kind == "city" and place.in_india}
    assert set(L.INDIA) <= states
    countries = {place.country for place in places if place.kind == "country"}
    assert len(countries) >= 195 and {"IN", "US", "GB", "AE", "DE", "SG", "CA", "AU"} <= countries
    labels = {place.label for place in places}
    assert {"Anywhere in India", "Remote", "Kolkata, West Bengal", "Mumbai, Maharashtra", "Anywhere in West Bengal",
            "London, United Kingdom", "Dubai, United Arab Emirates", "Anywhere in Germany"} <= labels
    # Stored values never contain a comma: the profile keeps a comma-separated list.
    assert all("," not in place.value for place in places)


def test_old_and_typed_values_resolve():
    assert L.resolve("Bangalore").value == "Bengaluru"
    assert L.resolve("Gurgaon").label == "Gurugram, Haryana"
    assert L.resolve("Kolkata, West Bengal").value == "Kolkata"
    assert L.resolve("Anywhere in India").value == "India"
    assert L.resolve("WFH").kind == "remote"
    assert L.resolve("London, UK").value == "London (United Kingdom)"
    assert L.resolve("Austin, TX").country == "US"
    assert L.resolve("UAE").kind == "country" and L.resolve("UAE").country == "AE"
    assert L.resolve("Udaipur (Tripura)").region == "Tripura" and L.resolve("Udaipur").region == "Rajasthan"


def test_location_match_by_city_metro_state_country_and_remote():
    assert _location_fit(("Kolkata",), "Salt Lake City, Kolkata") == 1.0
    assert _location_fit(("Kolkata",), "Chennai, Tamil Nadu") == 0.0
    assert _location_fit(("Delhi",), "Gurugram, Haryana") == 1.0  # one NCR job market
    assert _location_fit(("West Bengal",), "Durgapur, West Bengal, India") == 1.0
    assert _location_fit(("India",), "Pune, Maharashtra") >= 0.9
    assert _location_fit(("India",), "London, United Kingdom") == 0.0
    assert _location_fit(("London (United Kingdom)",), "London, England, United Kingdom") == 1.0
    assert _location_fit(("United States",), "Austin, TX") >= 0.9
    # Remote: open to India by default; a US-only remote job fits only a user who chose the US.
    assert _location_fit(("Kolkata", "Remote"), "Remote", "remote") == 1.0
    assert _location_fit(("Kolkata",), "Remote - US only", "remote") == 0.0
    assert _location_fit(("United States", "Remote"), "Remote - US only", "remote") == 1.0


def test_job_sites_get_the_full_place_name():
    assert _linkedin_location("Kolkata") == ("Kolkata, West Bengal, India", "")
    assert _linkedin_location("London (United Kingdom)") == ("London, United Kingdom", "")
    assert _linkedin_location("Remote") == ("India", "&f_WT=2")
    assert "jobs-in-kolkata?" in _naukri_search_url("Data Analyst", "Kolkata", SearchConfig())
    assert "jobs-in-india?" in _naukri_search_url("Data Analyst", "India", SearchConfig())
