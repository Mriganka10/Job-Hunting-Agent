"""Storage for AI results.

- ``ai_results``: one student's results (cover letters, mock-test reviews, coach
  notes). Deleted with the account and included in the data export.
- ``ai_cache``: shared results without personal data (company research, search
  titles, web job searches), reused for every student until they expire.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from . import db
from .ops_db import J, _all, _json, _one, _q


def digest(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:32]


def save_result(user_email: str, kind: str, ref: str, payload: dict[str, Any]) -> None:
    email = db.normalize_email(user_email)
    with db.connection() as conn:
        _q(conn, "DELETE FROM ai_results WHERE user_email = ? AND kind = ? AND ref = ?", (email, kind, str(ref)[:200]))
        _q(conn, "INSERT INTO ai_results (user_email, kind, ref, payload, ts) VALUES (?, ?, ?, ?, ?)",
           (email, kind, str(ref)[:200], J(payload), time.time()))


def result(user_email: str, kind: str, ref: str, max_age_seconds: float | None = None) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT payload, ts FROM ai_results WHERE user_email = ? AND kind = ? AND ref = ?",
                   (db.normalize_email(user_email), kind, str(ref)[:200]))
    if not row or (max_age_seconds is not None and time.time() - float(row["ts"]) > max_age_seconds):
        return None
    payload = _json(row.get("payload"), {})
    return {**payload, "saved_at": float(row["ts"])} if isinstance(payload, dict) else None


def results_for_export(user_email: str) -> list[dict[str, Any]]:
    with db.connection() as conn:
        rows = _all(conn, "SELECT kind, ref, payload, ts FROM ai_results WHERE user_email = ? ORDER BY ts", (db.normalize_email(user_email),))
    return [{"kind": row["kind"], "ref": row["ref"], "ts": row["ts"], "payload": _json(row.get("payload"), {})} for row in rows]


def cached(key: str, max_age_seconds: float) -> dict[str, Any] | None:
    with db.connection() as conn:
        row = _one(conn, "SELECT payload, ts FROM ai_cache WHERE cache_key = ?", (key,))
    if not row or time.time() - float(row["ts"]) > max_age_seconds:
        return None
    payload = _json(row.get("payload"), None)
    return payload if isinstance(payload, dict) else None


def cache(key: str, payload: dict[str, Any]) -> None:
    with db.connection() as conn:
        _q(conn, "DELETE FROM ai_cache WHERE cache_key = ?", (key,))
        _q(conn, "INSERT INTO ai_cache (cache_key, payload, ts) VALUES (?, ?, ?)", (key, J(payload), time.time()))
