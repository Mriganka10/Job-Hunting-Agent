"""AI for practice (OpenAI, gpt-6-luna by default): job-specific interview questions,
mock-test answer reviews and the progress coach.

- Interview questions use only the job posting and its skills (no student data),
  and are shared by every student practising for that posting.
- Mock-test reviews and the coach use the student's answers and scores, so they
  need the student's AI consent and are stored with their account.

Every feature returns None when AI is off, over budget, refused or failed; the
built-in questions, scorecard and progress page then work exactly as before.
"""

from __future__ import annotations

import re
from typing import Any

from . import ai_store, llm_client

QUESTIONS_TTL = 14 * 24 * 3600


def job_interview_questions(focus: dict[str, Any], level: str) -> list[str]:
    """4 to 6 interview questions written for one posting and level."""
    if not llm_client.enabled_for("practice") or not focus.get("title"):
        return []
    description = " ".join(focus.get("responsibilities") or []) + " " + " ".join(focus.get("skills") or [])
    key = "interview:" + ai_store.digest(focus.get("title"), focus.get("company"), description[:3000], level)
    stored = ai_store.cached(key, QUESTIONS_TTL)
    if stored is not None:
        return list(stored.get("questions") or [])
    parsed = llm_client.call_json(
        "interview_questions",
        instructions=(
            "Write interview questions that this employer would plausibly ask for this posting, at the candidate level "
            "given: a mix of role-specific technical or functional questions, one scenario question based on the "
            "responsibilities, and one behavioural question about a requirement. Each must be answerable aloud in about "
            "two minutes, one sentence long, and specific to the posting. No questions about age, family, religion or "
            "other personal matters. Return 4 to 6 questions."
        ),
        data={"job title": str(focus.get("title")), "company": str(focus.get("company") or "not given"),
              "level": level, "responsibilities": "\n".join(focus.get("responsibilities") or [])[:3000],
              "skills": ", ".join(focus.get("skills") or [])[:600], "skill gaps": ", ".join(focus.get("gaps") or [])[:300]},
        schema={"type": "object", "properties": {"questions": {"type": "array", "items": {"type": "string"}}},
                "required": ["questions"], "additionalProperties": False},
        schema_name="interview_questions", group="practice", max_output_tokens=700, timeout=(5, 30),
    )
    if parsed is None:
        return []
    questions = [" ".join(str(item).split()) for item in parsed.get("questions", []) if isinstance(item, str)]
    questions = [item for item in questions if 20 <= len(item) <= 300 and item.endswith("?")][:6]
    ai_store.cache(key, {"questions": questions})
    return questions


def mock_test_review(record: dict[str, Any]) -> dict[str, Any] | None:
    """Why the wrong answers were wrong, the concept behind each, and a one-week study plan."""
    card = record.get("scorecard") or {}
    review = [item for item in card.get("review") or [] if item.get("status") != "correct"]
    if not card or not llm_client.enabled_for("practice", personal=True):
        return None
    mistakes = []
    for item in review[:15]:
        options = item.get("options") or []
        chosen = item.get("selected_index")
        correct = item.get("correct_index")
        mistakes.append({
            "number": item.get("number"), "topic": item.get("topic_label"), "question": str(item.get("question"))[:600],
            "chosen": options[chosen] if isinstance(chosen, int) and 0 <= chosen < len(options) else "Not answered",
            "correct": options[correct] if isinstance(correct, int) and 0 <= correct < len(options) else "",
        })
    topics = [{"topic": row.get("label"), "percent": row.get("percent")} for row in card.get("topic_breakdown") or []]
    parsed = llm_client.call_json(
        "mock_test_review",
        instructions=(
            "You are a placement coach reviewing a student's mock test for the job named. For each wrong or unanswered "
            "question, explain in one or two sentences why the correct answer is right and name the concept to revise. "
            "Then give a short summary of the result and a 7-day study plan (one focused task per day, 20 to 40 minutes) "
            "built around the weakest topics. Be specific, encouraging and honest. Use only the data given."
        ),
        data={"job": f"{record.get('job_title') or ''} {record.get('company') or ''}".strip() or "general practice",
              "score": f"{card.get('correct', 0)}/{card.get('total', 0)} ({card.get('percent', 0)}%)",
              "topics": str(topics)[:2000], "mistakes": str(mistakes)[:9000]},
        schema={"type": "object", "properties": {
            "summary": {"type": "string"},
            "mistakes": {"type": "array", "items": {"type": "object", "properties": {
                "number": {"type": "integer"}, "why": {"type": "string"}, "concept": {"type": "string"}},
                "required": ["number", "why", "concept"], "additionalProperties": False}},
            "study_plan": {"type": "array", "items": {"type": "object", "properties": {
                "day": {"type": "integer"}, "focus": {"type": "string"}, "task": {"type": "string"}},
                "required": ["day", "focus", "task"], "additionalProperties": False}},
            "next_step": {"type": "string"}},
            "required": ["summary", "mistakes", "study_plan", "next_step"], "additionalProperties": False},
        schema_name="mock_test_review", group="practice", personal=True, max_output_tokens=2200, timeout=(5, 45),
    )
    if not isinstance(parsed, dict) or not str(parsed.get("summary") or "").strip():
        return None
    text = lambda value, size=500: " ".join(str(value or "").split())[:size]  # noqa: E731
    return {
        "summary": text(parsed.get("summary"), 800),
        "mistakes": [{"number": item.get("number"), "why": text(item.get("why")), "concept": text(item.get("concept"), 120)}
                     for item in parsed.get("mistakes", []) if isinstance(item, dict)][:15],
        "study_plan": [{"day": item.get("day"), "focus": text(item.get("focus"), 120), "task": text(item.get("task"), 300)}
                       for item in parsed.get("study_plan", []) if isinstance(item, dict)][:7],
        "next_step": text(parsed.get("next_step"), 300),
    }


def progress_coach(summary: dict[str, Any], trends: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """A short coaching note from the student's own progress numbers: what is going well, what to focus on, next 7 days."""
    if not llm_client.enabled_for("practice", personal=True):
        return None
    parsed = llm_client.call_json(
        "progress_coach",
        instructions=(
            "You are a placement coach. From the student's progress data, write: a one-sentence headline; up to 3 things "
            "going well; up to 3 focus areas, each with why it matters; and a plan for the next 7 days with one concrete "
            "task per day (resume, mock test, mock interview, applications or a skill). Refer to the numbers given; never "
            "invent results. If there is little data, say what to do first."
        ),
        data={"progress": str(summary)[:6000], "trends": str(trends or {})[:3000]},
        schema={"type": "object", "properties": {
            "headline": {"type": "string"}, "going_well": {"type": "array", "items": {"type": "string"}},
            "focus_areas": {"type": "array", "items": {"type": "object", "properties": {
                "area": {"type": "string"}, "why": {"type": "string"}}, "required": ["area", "why"], "additionalProperties": False}},
            "plan": {"type": "array", "items": {"type": "object", "properties": {
                "day": {"type": "integer"}, "task": {"type": "string"}}, "required": ["day", "task"], "additionalProperties": False}}},
            "required": ["headline", "going_well", "focus_areas", "plan"], "additionalProperties": False},
        schema_name="progress_coach", group="practice", personal=True, max_output_tokens=1200, timeout=(5, 40),
    )
    if not isinstance(parsed, dict) or not str(parsed.get("headline") or "").strip():
        return None
    text = lambda value, size=300: re.sub(r"\s+", " ", str(value or "")).strip()[:size]  # noqa: E731
    return {
        "headline": text(parsed.get("headline")),
        "going_well": [text(item) for item in parsed.get("going_well", []) if str(item).strip()][:3],
        "focus_areas": [{"area": text(item.get("area"), 120), "why": text(item.get("why"))} for item in parsed.get("focus_areas", []) if isinstance(item, dict)][:3],
        "plan": [{"day": item.get("day"), "task": text(item.get("task"))} for item in parsed.get("plan", []) if isinstance(item, dict)][:7],
    }
