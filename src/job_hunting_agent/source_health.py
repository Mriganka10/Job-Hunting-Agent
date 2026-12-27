"""Why a job source returned no leads: answered empty, blocked, rate-limited or unreachable.

Most adapters swallow network errors on purpose (one broken board must never
break a run). Without this module, a board that could not be reached looked
exactly like a board with no postings for the user's roles, and the app told
the user "No postings for your roles" when the real cause was the network.

``http_client`` records the outcome of every request (HTTP status code, error
type, or a cache hit) by host. After an adapter finishes, ``classify`` looks at
the outcomes for that source's hosts since the adapter started and names the
cause. The log is process-wide and time-stamped, so concurrent runs share it;
that is acceptable because blocking and network state are shared too.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from urllib.parse import urlsplit

# Hosts each source talks to (suffix match).
SOURCE_HOSTS: dict[str, tuple[str, ...]] = {
    "linkedin": ("linkedin.com",),
    "naukri": ("naukri.com",),
    "himalayas": ("himalayas.app",),
    "remotive": ("remotive.com",),
    "arbeitnow": ("arbeitnow.com",),
    "jobicy": ("jobicy.com",),
    "remoteok": ("remoteok.com",),
    "adzuna": ("adzuna.com",),
    "careerjet": ("careerjet.net", "careerjet.com"),
    "jooble": ("jooble.org",),
    "jsearch": ("openwebninja.com", "rapidapi.com"),
    "careers": ("greenhouse.io", "lever.co", "ashbyhq.com"),
}
KEYED_SOURCES = frozenset({"adzuna", "careerjet", "jooble", "jsearch"})

# Statuses, from best to worst. "ok" and "empty" mean the source answered.
ANSWERED = frozenset({"ok", "empty"})
TIMEOUT_ERRORS = frozenset({"Timeout", "ReadTimeout", "ConnectTimeout"})

_MAX_EVENTS = 4000
_events: deque[tuple[float, str, int | str]] = deque(maxlen=_MAX_EVENTS)
_lock = threading.Lock()


def record(url: str, outcome: int | str) -> None:
    host = (urlsplit(url).hostname or "").casefold()
    if not host:
        return
    with _lock:
        _events.append((time.monotonic(), host, outcome))


def clear() -> None:
    with _lock:
        _events.clear()


def outcomes(source: str, since: float) -> list[int | str]:
    hosts = SOURCE_HOSTS.get(source, ())
    if not hosts:
        return []
    with _lock:
        return [outcome for stamp, host, outcome in _events
                if stamp >= since and any(host == item or host.endswith("." + item) for item in hosts)]


def classify(source: str, since: float, leads: int, error: str = "") -> tuple[str, str]:
    """(status, detail) for one source after a search.

    status is one of: ok, empty, rate_limited, blocked, auth, unreachable,
    timeout, error, skipped, not_applicable. detail is short evidence such as "HTTP 429".
    """
    if leads:
        return "ok", ""
    # Adapters name causes the HTTP log cannot see: a page served without its
    # listings ("blocked:...") or a source that does not cover the chosen places.
    if error.startswith("blocked:"):
        return "blocked", error.split(":", 1)[1]
    if error.startswith("region:"):
        return "not_applicable", error.split(":", 1)[1]
    seen = outcomes(source, since)
    codes = [item for item in seen if isinstance(item, int)]
    errors = [item for item in seen if isinstance(item, str) and item != "cache"]
    if any(200 <= code < 300 for code in codes) or "cache" in seen:
        return "empty", ""
    if any(code in (429, 999) for code in codes):
        return "rate_limited", f"HTTP {next(code for code in codes if code in (429, 999))}"
    if source in KEYED_SOURCES and any(code in (401, 403) for code in codes):
        return "auth", f"HTTP {next(code for code in codes if code in (401, 403))}"
    if any(code in (401, 403, 406) for code in codes):
        return "blocked", f"HTTP {next(code for code in codes if code in (401, 403, 406))}"
    if codes:
        return "error", f"HTTP {codes[-1]}"
    if any(item in TIMEOUT_ERRORS for item in errors):
        return "timeout", next(item for item in errors if item in TIMEOUT_ERRORS)
    if errors:
        return "unreachable", errors[-1]
    if error:
        return "error", error
    # No request at all: the adapter stopped early (budget or circuit breaker).
    return "skipped", ""


def run_health(stats: dict[str, dict[str, object]]) -> str:
    """ok: every enabled source answered; degraded: some failed; unreachable: none answered."""
    enabled = [item for item in stats.values() if item.get("status") not in ("disabled", "not_applicable")]
    if not enabled:
        return "ok"
    answered = [item for item in enabled if item.get("status") in ANSWERED]
    if not answered:
        return "unreachable"
    return "ok" if len(answered) == len(enabled) else "degraded"
