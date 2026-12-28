"""Job families: equivalent titles by level, non-technical skill matching and glued skill rows."""
from job_hunting_agent.job_families import family_of, family_search_titles, levels_for
from job_hunting_agent.models import CandidateProfile, JobLead, Resume
from job_hunting_agent.portals import build_search_intent, ineligible_reason, intent_role_fit
from job_hunting_agent.resume import _split_glued_skills
from job_hunting_agent.role_catalog import search_titles

PM_JD = ("We are looking for a product manager to own the roadmap, work with engineering and design, define requirements, "
         "drive growth experiments, analyse funnels and metrics, and communicate with stakeholders. 8+ years of product management experience.")


def _intent(roles, years, skills=("SQL", "Agile"), locations=("Bengaluru",)):
    resume = Resume(path="r.txt", text="", inferred_skills=skills, inferred_roles=roles, sections={})
    return build_search_intent(resume, CandidateProfile(target_roles=roles, skills=skills, locations=locations, experience_years=years))


def test_senior_candidates_search_the_whole_family_at_their_level():
    intent = _intent(("Principal Product Manager",), 12)
    titles = intent.query_roles
    assert titles[0] == "Principal Product Manager" and len(titles) >= 6
    assert {"Group Product Manager", "Head of Product", "Senior Product Manager", "Director of Product"} <= set(titles)
    assert not any("Associate" in title or "Junior" in title for title in titles)


def test_freshers_search_only_entry_level_titles():
    assert levels_for(0.5) == (0,)
    titles = family_search_titles(("Product Manager",), 0.5)
    assert "Associate Product Manager" in titles and "Head of Product" not in titles and "Senior Product Manager" not in titles
    assert "Junior Principal Product Manager" not in search_titles(("Principal Product Manager",), 1)


def test_families_are_told_apart():
    assert family_of("Product Marketing Manager").key == "marketing"
    assert family_of("Senior Product Designer").key == "design"
    assert family_of("HR Business Partner").key == "hr"
    assert family_of("Head of Product").key == "product"


def test_equivalent_titles_match_but_other_families_do_not():
    intent = _intent(("Principal Product Manager",), 12)
    assert intent_role_fit(intent, "Head of Product", PM_JD) >= 0.8
    assert intent_role_fit(intent, "Senior Product Designer", "Figma and prototyping") < 0.38


def test_product_job_is_not_dropped_for_naming_no_tools():
    intent = _intent(("Principal Product Manager",), 12, skills=("Snowflake", "Talend"))
    job = JobLead(portal="linkedin", title="Senior Product Manager", company="ShopKart", location="Bengaluru, Karnataka, India",
                  url="https://example.org/pm", description=PM_JD, link_status="active")
    assert ineligible_reason(job, intent, None) is None
    # A technical role still needs its tools: no free pass for engineering postings.
    dev = _intent(("Python Developer",), 3, skills=("Python", "Django"))
    java = JobLead(portal="linkedin", title="Java Developer", company="X", location="Bengaluru, Karnataka, India",
                   url="https://example.org/j", description="Java, Spring Boot and Hibernate. 2-4 years of experience.", link_status="active")
    assert ineligible_reason(java, dev, None) is not None


def test_glued_skill_rows_from_multi_column_pdfs_are_split():
    assert _split_glued_skills("Snowflake Google Analytics Talend Clevertap Conversational AI") == [
        "Snowflake", "Google Analytics", "Talend", "CleverTap", "Conversational AI"]
    assert _split_glued_skills("Wordpress Shopify") == ["WordPress", "Shopify"]
    assert _split_glued_skills("Machine Learning") == []  # one skill stays one skill
    assert _split_glued_skills("Object Oriented Programming") == []  # nothing known to split on
