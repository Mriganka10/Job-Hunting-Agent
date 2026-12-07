"""More searches per run (same-job titles, early-career variants) without losing relevance."""
from job_hunting_agent.config import SearchConfig
from job_hunting_agent.models import CandidateProfile, JobLead, Resume
from job_hunting_agent.partner_sources import _query_pairs
from job_hunting_agent.portals import build_search_intent, rank_job_leads
from job_hunting_agent.role_catalog import catalog_payload, related_titles, search_titles

PROFILE = CandidateProfile(target_roles=("Data Analyst",), locations=("Kolkata",),
                           skills=("SQL", "Excel", "Power BI", "Python", "Tableau"), experience_years=0.5)
RESUME = Resume("r.txt", "SQL Excel Power BI", PROFILE.skills, PROFILE.target_roles, {})


def _lead(key: str, title: str, description: str, location: str = "Kolkata") -> JobLead:
    return JobLead("adzuna", title, f"{key} Co", location, f"https://jobs.example/{key}", description)


def test_search_titles_start_with_target_roles_then_variants():
    titles = search_titles(("Data Analyst", "Business Analyst"), 0.5)
    assert titles[:2] == ("Data Analyst", "Business Analyst")
    assert "Junior Data Analyst" in titles and "Business Data Analyst" in titles and "Business Systems Analyst" in titles
    assert "MIS Analyst" in search_titles(("Data Analyst",), 0.5)
    assert len(titles) <= 8 and len(set(t.casefold() for t in titles)) == len(titles)
    # Experienced candidates are not sent junior or fresher searches.
    assert not any("Junior" in t or "Fresher" in t for t in search_titles(("Data Engineer",), 6))
    # Unknown roles still search exactly what the user typed.
    assert search_titles(("Quantum Widget Wrangler",), 3) == ("Quantum Widget Wrangler",)


def test_same_job_titles_exclude_neighbouring_careers():
    assert "Product Analyst" not in related_titles(("Data Analyst",))
    assert "Data Scientist" not in related_titles(("Machine Learning Engineer",))


def test_sources_receive_the_wider_search_list():
    intent = build_search_intent(RESUME, PROFILE)
    assert intent.roles == ("Data Analyst",)
    assert len(intent.query_roles) > 3
    pairs = _query_pairs(intent, 6)
    assert len({role for role, _ in pairs}) == 6  # six different searches, not one


def test_alternative_titles_match_but_rank_below_exact_titles():
    intent = build_search_intent(RESUME, PROFILE)
    jobs = [
        _lead("exact", "Data Analyst", "SQL, Excel and Power BI dashboards. 0-1 years of experience."),
        _lead("mis", "MIS Analyst", "SQL, Excel and Power BI dashboards. 0-1 years of experience."),
        _lead("product", "Product Analyst", "SQL, Excel and Power BI dashboards. 0-1 years of experience."),
        _lead("senior", "Senior Data Analyst", "SQL and Power BI. 5+ years of experience."),
        _lead("chennai", "Data Analyst", "SQL and Power BI. 0-1 years of experience.", location="Chennai"),
    ]
    ranked = rank_job_leads(jobs, intent, RESUME, SearchConfig(validate_job_links=False))
    assert [job.company for job in ranked] == ["exact Co", "mis Co"]
    assert ranked[0].match_score > ranked[1].match_score


def test_role_catalog_defaults_put_resume_roles_first():
    payload = catalog_payload(["machine learning engineer"])
    assert payload["defaults"][0] == "Machine Learning Engineer"
    assert len(payload["roles"]) > 150
