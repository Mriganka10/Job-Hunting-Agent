"""Real AI / ML postings in Kolkata (Dec 2026) and what a 7-month AI developer should see.

The postings were copied from public listings. Hidden ones need more
experience than the candidate has, are a different job, or are in another
city. This guards the filters against drifting from a recruiter's judgement.
"""
import pytest

from job_hunting_agent.config import SearchConfig
from job_hunting_agent.models import CandidateProfile, JobLead
from job_hunting_agent.portals import build_search_intent, rank_job_leads
from job_hunting_agent.resume import parse_resume

POSTINGS = [
    ("PCBL", "Team Member AI Engineer", "Kolkata", "Building intelligent systems using Machine Learning and AI technologies. Experience: 0-3 Years. Freshers can apply. Certifications in Python. B.Tech.", True),
    ("APPSeCONNECT", "AI Engineer", "Kolkata, West Bengal, India", "Min Experience 1 years. Fresher but with proven experience leading a live AI project. Python, machine learning, LLM, deployment.", False),
    ("Tech Mahindra", "Machine Learning Engineer", "Kolkata, West Bengal", "0–3 years. Python, Machine Learning, Deep Learning, TensorFlow, model deployment.", True),
    ("Opvia.in", "Machine Learning Engineer", "Kolkata/Remote", "Experience : 1-5 years. Knowledge of data handling and preprocessing. Basic understanding of statistics and algorithms. Python, scikit-learn.", False),
    ("Huquo", "Machine Learning Intern", "Kolkata", "0-1 years. Python, Machine Learning, Pandas, NumPy, data preprocessing.", True),
    ("Ernst & Young LLP", "Artificial Intelligence Engineer", "Kolkata", "We are looking for a Staff AI Engineer with 2-4 years of overall experience to build and deploy AI-driven products. Python, ML.", False),
    ("Accenture", "AI / ML Engineer", "Kolkata", "The candidate should have minimum 3 years of experience in Machine Learning (ML). Python, deep learning. This position is based at our Kolkata office.", False),
    ("hoichoi", "Artificial Intelligence Engineer", "Kolkata", "2–6 years of hands-on experience building and deploying ML/AI systems in production. Python, PyTorch, MLOps.", False),
    ("Datavruti", "AI Engineer (3 years) Python ML GenAI", "Kolkata", "3 years experience required. Python, machine learning fundamentals, model training, inference pipelines.", False),
    ("CodeClouds", "Machine Learning Engineer (Generative AI & ML Specialist)", "Kolkata, India", "Seniority Senior. Experience Required 3+ Years. Classical Machine Learning, Deep Learning, Generative AI.", False),
    ("iMerit", "Data Annotation Analyst", "Kolkata, West Bengal", "Evaluate, review and annotate high-volume image and video datasets on web platforms. 0-1 years.", False),
    ("Capgemini", "Machine Learning Engineer", "Bengaluru, Karnataka", "0-2 years. Python, machine learning, TensorFlow.", False),  # wrong city
    ("Google", "Machine Learning Engineer", "Kolkata, West Bengal", "Suited to early-career professionals and strong freshers. Python, Machine Learning, Deep Learning, PyTorch/TensorFlow.", True),
    ("PwC", "Node.js Developer", "Kolkata", "Min. 3 years. Node.js, Express.", False),
]


@pytest.mark.parametrize("roles", [("AI Engineer", "ML Engineer"), ("AI Developer",)])
def test_market_postings_match_a_recruiters_call(tmp_path, roles):
    path = tmp_path / "resume.txt"
    path.write_text(
        "Asha Roy\nasha.roy@example.com | +91 90000 00000 | Kolkata\n"
        "Experience\nAI Developer, Example Labs (May 2026 - Present)\n"
        "Skills\nPython, SQL, Machine Learning, Deep Learning, TensorFlow, Scikit-learn, Pandas, NumPy\n",
        encoding="utf-8",
    )
    resume = parse_resume(path)
    profile = CandidateProfile(target_roles=roles, locations=("Kolkata",), experience_years=0.5,
                               skills=("Python", "SQL", "Machine Learning", "Deep Learning", "Tensorflow", "Keras",
                                       "Scikit-learn", "Pandas", "NumPy", "Docker", "AWS", "NLTK", "OpenCV"))
    intent = build_search_intent(resume, profile)
    leads = [JobLead(portal="linkedin", title=title, company=company, location=location, url=f"https://example.org/{index}", description=text)
             for index, (company, title, location, text, _) in enumerate(POSTINGS)]
    shown = {job.company for job in rank_job_leads(leads, intent, resume, SearchConfig())}
    expected = {company for company, *_, keep in POSTINGS if keep}
    assert shown == expected
