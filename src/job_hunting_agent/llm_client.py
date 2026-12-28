"""One guarded path for every LLM call (ATS writing review, interview review, MCQs).

Guardrails applied to every call:

- Spend caps: a daily budget for the whole deployment and a smaller one per
  user (``JOB_AGENT_LLM_DAILY_BUDGET_USD``, ``JOB_AGENT_LLM_USER_DAILY_BUDGET_USD``),
  plus a token cap per agent run (``JOB_AGENT_LLM_RUN_TOKEN_BUDGET``). When a
  cap is reached the call is skipped and the caller uses its local evaluator.
- Untrusted text (job descriptions, resumes, answers) is wrapped in DATA
  blocks with a policy that it is never to be followed as instructions.
- Protected attributes are removed from resume text before it is sent.
- Structured JSON output is required; anything that does not parse is dropped.
- Usage and latency are recorded for metrics; prompts and keys are never logged.
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import re
import time
from typing import Any

import requests

from . import http_client, ops_db
from .guardrails import DATA_POLICY, data_block

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gpt-6-luna"
# Reasoning models (gpt-5/gpt-6/o-series) think before answering; their thinking counts
# against max_output_tokens, so calls get extra room and a reasoning effort setting.
_REASONING_MODEL = re.compile(r"^(?:gpt-5|gpt-6|o\d)", re.I)
REASONING_EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")
# Feature groups, each with its own optional model / key / effort settings
# (JOB_AGENT_<GROUP>_LLM_MODEL ...), falling back to the shared JOB_AGENT_LLM_*.
GROUPS = {"search": "SEARCH", "resume": "RESUME", "practice": "PRACTICE", "research": "RESEARCH"}
# Calls outside a signed-in user (the local CLI on the operator's own resume) may use AI.
# The web app turns this off, so every call that sends a student's CV or answers needs
# that student's AI consent.
ALLOW_ANONYMOUS = True

# Tokens still available to the current agent run (None = no run-level cap set).
RUN_TOKEN_BUDGET: contextvars.ContextVar[list[int] | None] = contextvars.ContextVar("job_agent_llm_run_budget", default=None)
CURRENT_USER: contextvars.ContextVar[str] = contextvars.ContextVar("job_agent_llm_user", default="")


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def start_run_budget(user_email: str = "") -> None:
    """Give the current context (one agent run) its own token allowance."""
    RUN_TOKEN_BUDGET.set([int(_env_float("JOB_AGENT_LLM_RUN_TOKEN_BUDGET", 80000))])
    CURRENT_USER.set(user_email or "")


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def cost_usd(input_tokens: int, output_tokens: int, web_searches: int = 0) -> float:
    # Defaults are gpt-6-luna list prices; set the env values if you use another model.
    price_in = _env_float("JOB_AGENT_LLM_PRICE_INPUT_PER_1M", 0.10)
    price_out = _env_float("JOB_AGENT_LLM_PRICE_OUTPUT_PER_1M", 0.50)
    per_search = _env_float("JOB_AGENT_LLM_WEB_SEARCH_PRICE", 0.01)
    return round(input_tokens * price_in / 1_000_000 + output_tokens * price_out / 1_000_000 + web_searches * per_search, 6)


def _group_envs(group: str, kind: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Feature-specific settings first, then the group's, then the shared one (the last default)."""
    name = GROUPS.get(group)
    if not name:
        return default
    group_env = f"JOB_AGENT_{name}_LLM_{kind}"
    if group_env in default:
        return default
    return (*default[:-1], group_env, default[-1]) if len(default) > 1 else (group_env, *default)


def reasoning_effort(model: str, group: str = "") -> str | None:
    """Effort for reasoning models ("low" by default: fast, cheap and enough for structured tasks)."""
    if not _REASONING_MODEL.match(model or ""):
        return None
    value = _key(_group_envs(group, "REASONING_EFFORT", ("JOB_AGENT_LLM_REASONING_EFFORT",))).lower() or "low"
    return value if value in REASONING_EFFORTS else "low"


def model_for(group: str = "", model_envs: tuple[str, ...] = ("JOB_AGENT_LLM_MODEL",)) -> str:
    return _key(_group_envs(group, "MODEL", model_envs)) or DEFAULT_MODEL


def consent_allows(user_email: str) -> bool:
    """A student's CV or answers go to an AI provider only after they agreed to it."""
    if not user_email:
        return ALLOW_ANONYMOUS
    try:
        return bool(ops_db.ai_consent_status(user_email).get("given"))
    except Exception:  # unknown consent is no consent
        return False


def enabled_for(group: str = "", user_email: str = "", *, personal: bool = False) -> bool:
    """True when a call in this group would be attempted (key set, AI on, consent when personal data is sent)."""
    if not enabled(_group_envs(group, "API_KEY", ("JOB_AGENT_LLM_API_KEY",))):
        return False
    return consent_allows(user_email or CURRENT_USER.get()) if personal else True


def budget_state(user_email: str = "") -> dict[str, Any]:
    daily_cap = _env_float("JOB_AGENT_LLM_DAILY_BUDGET_USD", 5.0)
    user_cap = _env_float("JOB_AGENT_LLM_USER_DAILY_BUDGET_USD", 0.25)
    try:
        spent = ops_db.llm_spend()
        user_spent = ops_db.llm_spend(user_email=user_email) if user_email else 0.0
    except Exception:  # metrics storage must never break a feature
        spent = user_spent = 0.0
    return {
        "daily_cap_usd": daily_cap, "daily_spent_usd": round(spent, 4),
        "user_cap_usd": user_cap, "user_spent_usd": round(user_spent, 4),
        "allowed": spent < daily_cap and (not user_email or user_spent < user_cap),
    }


def _key(names: tuple[str, ...]) -> str:
    return next((os.getenv(name, "").strip() for name in names if os.getenv(name, "").strip()), "")


def enabled(key_envs: tuple[str, ...] = ("JOB_AGENT_LLM_API_KEY",)) -> bool:  # noqa: D401
    return bool(_key(key_envs)) and os.getenv("JOB_AGENT_LLM", "on").strip().lower() not in {"off", "false", "0"}


def call_json(
    feature: str,
    *,
    instructions: str,
    data: dict[str, str],
    schema: dict[str, Any],
    schema_name: str,
    key_envs: tuple[str, ...] = ("JOB_AGENT_LLM_API_KEY",),
    endpoint_envs: tuple[str, ...] = ("JOB_AGENT_LLM_ENDPOINT",),
    model_envs: tuple[str, ...] = ("JOB_AGENT_LLM_MODEL",),
    max_output_tokens: int = 1200,
    timeout: float | tuple[float, float] = 25,
    user_email: str = "",
    max_chars_per_block: int = 16000,
    group: str = "",
    personal: bool = False,
    tools: list[dict[str, Any]] | None = None,
    max_tool_calls: int | None = None,
    sources_out: list[str] | None = None,
) -> dict[str, Any] | None:
    """Run one structured-output call; ``None`` means "use the local fallback".

    ``group`` picks the feature group's own model/key/effort settings when set.
    ``personal`` marks calls that send the student's CV, answers or results: they
    run only with the student's AI consent. ``tools`` enables hosted tools such as
    ``[{"type": "web_search"}]``; cited URLs are appended to ``sources_out``.
    """
    key_envs = _group_envs(group, "API_KEY", key_envs)
    api_key = _key(key_envs)
    if not api_key or os.getenv("JOB_AGENT_LLM", "on").strip().lower() in {"off", "false", "0"}:
        return None
    user_email = user_email or CURRENT_USER.get()
    if personal and not consent_allows(user_email):
        _emit(feature, "skipped_consent", user_email)
        return None
    endpoint = _key(_group_envs(group, "ENDPOINT", endpoint_envs)) or "https://api.openai.com/v1/responses"
    model = model_for(group, model_envs)
    effort = reasoning_effort(model, group)
    expected_output = int(max_output_tokens)
    if effort and effort != "none":
        # The model's thinking is billed as output and counts against the limit; without
        # this headroom a long answer is cut off and the call falls back to local logic.
        max_output_tokens = int(max_output_tokens) + int(_env_float("JOB_AGENT_LLM_REASONING_HEADROOM", 4000))
    prompt = "\n\n".join([instructions.strip(), DATA_POLICY, *(data_block(label, text, max_chars_per_block) for label, text in data.items())])
    estimated_in = estimate_tokens(prompt)
    budget = budget_state(user_email)
    run_budget = RUN_TOKEN_BUDGET.get()
    if not budget["allowed"]:
        _emit(feature, "skipped_budget", user_email)
        return None
    # The run allowance is checked against the expected answer; real usage (thinking included) is charged after.
    if run_budget is not None and run_budget[0] < estimated_in + expected_output:
        _emit(feature, "skipped_run_budget", user_email)
        return None
    body: dict[str, Any] = {
        "model": model,
        "store": False,
        "input": prompt,
        "max_output_tokens": int(max_output_tokens),
        "text": {"format": {"type": "json_schema", "name": schema_name, "strict": True, "schema": schema}},
    }
    if effort:
        body["reasoning"] = {"effort": effort}
    if tools:
        body["tools"] = tools
        if max_tool_calls:
            body["max_tool_calls"] = int(max_tool_calls)
    started = time.monotonic()
    input_tokens, output_tokens, ok, searches = estimated_in, 0, False, 0
    try:
        response = http_client.post(
            endpoint,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=body,
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
        searches = sum(1 for item in payload.get("output", []) or [] if isinstance(item, dict) and item.get("type") == "web_search_call")
        if sources_out is not None:
            sources_out.extend(_cited_urls(payload))
        if payload.get("status") == "incomplete":
            reason = (payload.get("incomplete_details") or {}).get("reason", "unknown")
            logger.info("LLM call for %s was incomplete (%s)", feature, reason)
            usage = payload.get("usage") or {}
            input_tokens = int(usage.get("input_tokens") or estimated_in)
            output_tokens = int(usage.get("output_tokens") or 0)
            return None
        usage = payload.get("usage") or {}
        input_tokens = int(usage.get("input_tokens") or estimated_in)
        output_text = payload.get("output_text") or next(
            (
                content.get("text", "")
                for item in payload.get("output", []) or []
                for content in item.get("content", []) or []
                if content.get("type") == "output_text"
            ),
            "",
        )
        output_tokens = int(usage.get("output_tokens") or estimate_tokens(output_text or ""))
        parsed = json.loads(output_text)
        ok = isinstance(parsed, dict)
        return parsed if ok else None
    except (requests.RequestException, KeyError, TypeError, ValueError, json.JSONDecodeError, AttributeError) as exc:
        # Type only: request exceptions can include URLs and headers.
        logger.info("LLM call for %s failed (%s)", feature, type(exc).__name__)
        return None
    finally:
        latency_ms = round((time.monotonic() - started) * 1000)
        if run_budget is not None:
            run_budget[0] -= input_tokens + output_tokens
        cost = cost_usd(input_tokens, output_tokens, searches)
        try:
            ops_db.record_llm_usage(feature, user_email=user_email, input_tokens=input_tokens, output_tokens=output_tokens, cost_usd=cost, ok=ok)
        except Exception:
            pass
        _emit(feature, "ok" if ok else "failed", user_email, latency_ms=latency_ms, tokens=input_tokens + output_tokens, cost_usd=cost)


def _cited_urls(payload: dict[str, Any]) -> list[str]:
    """URLs the answer cites (web search annotations)."""
    urls: list[str] = []
    for item in payload.get("output", []) or []:
        for content in (item.get("content", []) if isinstance(item, dict) else []) or []:
            for note in (content.get("annotations", []) if isinstance(content, dict) else []) or []:
                url = note.get("url") if isinstance(note, dict) else None
                if isinstance(url, str) and url.startswith(("http://", "https://")) and url not in urls:
                    urls.append(url)
    return urls


def _emit(feature: str, outcome: str, user_email: str, **values: Any) -> None:
    from .metrics import emit

    emit("llm_call", user_email=user_email, persist=False, feature=feature, outcome=outcome, **values)
