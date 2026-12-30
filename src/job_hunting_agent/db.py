from __future__ import annotations

import re
import json
import os
import sqlite3
import threading
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


DATA_DIR = Path(os.getenv("JOB_AGENT_DATA_DIR", "data"))
DATABASE_URL = os.getenv("JOB_AGENT_DATABASE_URL", f"sqlite:///{DATA_DIR / 'job_agent.db'}")
IS_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))
_run_payload_lock = threading.RLock()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


@contextmanager
def connection() -> Iterator[Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if IS_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            yield conn
            conn.commit()
    else:
        db_path = DATABASE_URL.replace("sqlite:///", "", 1)
        with closing(sqlite3.connect(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn


def init_db() -> None:
    if IS_POSTGRES:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
              id SERIAL PRIMARY KEY,
              email VARCHAR(320) UNIQUE NOT NULL,
              created_at TIMESTAMPTZ NOT NULL,
              last_login_at TIMESTAMPTZ
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS otp_codes (
              id SERIAL PRIMARY KEY,
              email VARCHAR(320) NOT NULL,
              code_hash VARCHAR(128) NOT NULL,
              expires_at TIMESTAMPTZ NOT NULL,
              consumed BOOLEAN NOT NULL DEFAULT FALSE,
              created_at TIMESTAMPTZ NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS email_verifications (
              id SERIAL PRIMARY KEY,
              email VARCHAR(320) UNIQUE NOT NULL,
              status VARCHAR(32) NOT NULL,
              provider VARCHAR(32) NOT NULL DEFAULT 'ses',
              requested_at TIMESTAMPTZ NOT NULL,
              verified_at TIMESTAMPTZ,
              last_checked_at TIMESTAMPTZ,
              detail TEXT NOT NULL DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_profiles (
              id SERIAL PRIMARY KEY,
              user_email VARCHAR(320) UNIQUE NOT NULL,
              profile_payload JSONB NOT NULL,
              resume_path TEXT NOT NULL DEFAULT '',
              resume_uri TEXT NOT NULL DEFAULT '',
              resume_name TEXT NOT NULL DEFAULT '',
              created_at TIMESTAMPTZ NOT NULL,
              updated_at TIMESTAMPTZ NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS run_records (
              id SERIAL PRIMARY KEY,
              user_email VARCHAR(320) NOT NULL,
              trigger VARCHAR(32) NOT NULL,
              ats_score INTEGER NOT NULL,
              job_count INTEGER NOT NULL,
              application_summary JSONB NOT NULL,
              output_dir TEXT NOT NULL,
              generated_at VARCHAR(64) NOT NULL,
              payload JSONB NOT NULL,
              created_at TIMESTAMPTZ NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS application_records (
              id SERIAL PRIMARY KEY,
              run_id INTEGER NOT NULL,
              user_email VARCHAR(320) NOT NULL,
              portal VARCHAR(64) NOT NULL,
              title TEXT NOT NULL,
              company TEXT NOT NULL,
              status VARCHAR(64) NOT NULL,
              recruiter_email VARCHAR(320) NOT NULL DEFAULT '',
              job_url TEXT NOT NULL,
              detail TEXT NOT NULL,
              draft_path TEXT NOT NULL DEFAULT '',
              created_at TIMESTAMPTZ NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_records (
              id SERIAL PRIMARY KEY,
              user_email VARCHAR(320) UNIQUE NOT NULL,
              active BOOLEAN NOT NULL DEFAULT TRUE,
              daily_at VARCHAR(5) NOT NULL,
              timezone VARCHAR(80) NOT NULL DEFAULT 'Asia/Kolkata',
              resume_path TEXT NOT NULL,
              resume_uri TEXT NOT NULL DEFAULT '',
              config_payload JSONB NOT NULL,
              next_run_at VARCHAR(64),
              last_run_at VARCHAR(64),
              last_error TEXT,
              last_result JSONB,
              created_at TIMESTAMPTZ NOT NULL,
              updated_at TIMESTAMPTZ NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS mock_interview_records (
              id SERIAL PRIMARY KEY,
              user_email VARCHAR(320) NOT NULL,
              status VARCHAR(32) NOT NULL,
              region VARCHAR(80) NOT NULL,
              accent VARCHAR(80) NOT NULL,
              roles JSONB NOT NULL,
              skills JSONB NOT NULL,
              questions JSONB NOT NULL,
              answers JSONB NOT NULL,
              score INTEGER NOT NULL DEFAULT 0,
              feedback JSONB NOT NULL,
              started_at TIMESTAMPTZ NOT NULL,
              completed_at TIMESTAMPTZ,
              created_at TIMESTAMPTZ NOT NULL,
              updated_at TIMESTAMPTZ NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS mock_test_records (
              id SERIAL PRIMARY KEY,
              user_email VARCHAR(320) NOT NULL,
              status VARCHAR(32) NOT NULL,
              run_id INTEGER,
              job_id TEXT NOT NULL DEFAULT '',
              job_title TEXT NOT NULL DEFAULT '',
              company TEXT NOT NULL DEFAULT '',
              test_length VARCHAR(16) NOT NULL,
              difficulty VARCHAR(16) NOT NULL,
              topics JSONB NOT NULL,
              questions JSONB NOT NULL,
              answers JSONB NOT NULL,
              score INTEGER NOT NULL DEFAULT 0,
              total INTEGER NOT NULL DEFAULT 0,
              score_percent DOUBLE PRECISION NOT NULL DEFAULT 0,
              scorecard JSONB NOT NULL,
              time_limit_seconds INTEGER NOT NULL DEFAULT 0,
              started_at TIMESTAMPTZ NOT NULL,
              completed_at TIMESTAMPTZ,
              created_at TIMESTAMPTZ NOT NULL,
              updated_at TIMESTAMPTZ NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_otp_codes_email ON otp_codes(email)",
            "CREATE INDEX IF NOT EXISTS idx_run_records_user ON run_records(user_email)",
            "CREATE INDEX IF NOT EXISTS idx_application_records_user ON application_records(user_email)",
            "CREATE INDEX IF NOT EXISTS idx_scheduler_records_active ON scheduler_records(active)",
            "CREATE INDEX IF NOT EXISTS idx_mock_interview_records_user ON mock_interview_records(user_email)",
            "CREATE INDEX IF NOT EXISTS idx_mock_test_records_user ON mock_test_records(user_email)",
        ]
    else:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              email TEXT UNIQUE NOT NULL,
              created_at TEXT NOT NULL,
              last_login_at TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS otp_codes (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              email TEXT NOT NULL,
              code_hash TEXT NOT NULL,
              expires_at TEXT NOT NULL,
              consumed INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS email_verifications (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              email TEXT UNIQUE NOT NULL,
              status TEXT NOT NULL,
              provider TEXT NOT NULL DEFAULT 'ses',
              requested_at TEXT NOT NULL,
              verified_at TEXT,
              last_checked_at TEXT,
              detail TEXT NOT NULL DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_profiles (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_email TEXT UNIQUE NOT NULL,
              profile_payload TEXT NOT NULL,
              resume_path TEXT NOT NULL DEFAULT '',
              resume_uri TEXT NOT NULL DEFAULT '',
              resume_name TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS run_records (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_email TEXT NOT NULL,
              trigger TEXT NOT NULL,
              ats_score INTEGER NOT NULL,
              job_count INTEGER NOT NULL,
              application_summary TEXT NOT NULL,
              output_dir TEXT NOT NULL,
              generated_at TEXT NOT NULL,
              payload TEXT NOT NULL,
              created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS application_records (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              run_id INTEGER NOT NULL,
              user_email TEXT NOT NULL,
              portal TEXT NOT NULL,
              title TEXT NOT NULL,
              company TEXT NOT NULL,
              status TEXT NOT NULL,
              recruiter_email TEXT NOT NULL DEFAULT '',
              job_url TEXT NOT NULL,
              detail TEXT NOT NULL,
              draft_path TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_records (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_email TEXT UNIQUE NOT NULL,
              active INTEGER NOT NULL DEFAULT 1,
              daily_at TEXT NOT NULL,
              timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
              resume_path TEXT NOT NULL,
              resume_uri TEXT NOT NULL DEFAULT '',
              config_payload TEXT NOT NULL,
              next_run_at TEXT,
              last_run_at TEXT,
              last_error TEXT,
              last_result TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS mock_interview_records (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_email TEXT NOT NULL,
              status TEXT NOT NULL,
              region TEXT NOT NULL,
              accent TEXT NOT NULL,
              roles TEXT NOT NULL,
              skills TEXT NOT NULL,
              questions TEXT NOT NULL,
              answers TEXT NOT NULL,
              score INTEGER NOT NULL DEFAULT 0,
              feedback TEXT NOT NULL,
              started_at TEXT NOT NULL,
              completed_at TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS mock_test_records (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_email TEXT NOT NULL,
              status TEXT NOT NULL,
              run_id INTEGER,
              job_id TEXT NOT NULL DEFAULT '',
              job_title TEXT NOT NULL DEFAULT '',
              company TEXT NOT NULL DEFAULT '',
              test_length TEXT NOT NULL,
              difficulty TEXT NOT NULL,
              topics TEXT NOT NULL,
              questions TEXT NOT NULL,
              answers TEXT NOT NULL,
              score INTEGER NOT NULL DEFAULT 0,
              total INTEGER NOT NULL DEFAULT 0,
              score_percent REAL NOT NULL DEFAULT 0,
              scorecard TEXT NOT NULL,
              time_limit_seconds INTEGER NOT NULL DEFAULT 0,
              started_at TEXT NOT NULL,
              completed_at TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_otp_codes_email ON otp_codes(email)",
            "CREATE INDEX IF NOT EXISTS idx_run_records_user ON run_records(user_email)",
            "CREATE INDEX IF NOT EXISTS idx_application_records_user ON application_records(user_email)",
            "CREATE INDEX IF NOT EXISTS idx_scheduler_records_active ON scheduler_records(active)",
            "CREATE INDEX IF NOT EXISTS idx_mock_interview_records_user ON mock_interview_records(user_email)",
            "CREATE INDEX IF NOT EXISTS idx_mock_test_records_user ON mock_test_records(user_email)",
        ]
    with connection() as conn:
        if IS_POSTGRES:
            # Web and worker tasks can boot together against a new database.
            # Serialize DDL so PostgreSQL's catalog does not see concurrent
            # CREATE TABLE IF NOT EXISTS races.
            conn.execute("SELECT pg_advisory_xact_lock(4815162342)")
        for statement in statements:
            conn.execute(statement)
        _ensure_column(conn, "scheduler_records", "timezone", "TEXT NOT NULL DEFAULT 'Asia/Kolkata'")
        _ensure_column(conn, "scheduler_records", "resume_uri", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "scheduler_records", "next_run_at", "TEXT")
        _ensure_column(conn, "scheduler_records", "last_run_at", "TEXT")
        _ensure_column(conn, "scheduler_records", "last_error", "TEXT")
        _ensure_column(conn, "scheduler_records", "last_result", "TEXT")
        _ensure_column(conn, "email_verifications", "provider", "TEXT NOT NULL DEFAULT 'ses'")
        _ensure_column(conn, "email_verifications", "verified_at", "TEXT")
        _ensure_column(conn, "email_verifications", "last_checked_at", "TEXT")
        _ensure_column(conn, "email_verifications", "detail", "TEXT NOT NULL DEFAULT ''")
        # The name the person registered with; shown in the greeting.
        _ensure_column(conn, "users", "display_name", "TEXT NOT NULL DEFAULT ''")
        # The run shown on the dashboard: NULL = the latest run (older accounts),
        # 0 = a fresh, empty workspace, N = run N opened from Run history.
        _ensure_column(conn, "users", "active_run_id", "INTEGER")
        # Whose resume and profile a run was for, for Run history (JSON).
        _ensure_column(conn, "run_records", "profile_summary", "TEXT NOT NULL DEFAULT ''")
        # 1 = the account's own resume (counts towards readiness), 0 = someone else's, NULL = not checked yet.
        _ensure_column(conn, "run_records", "own_resume", "INTEGER")
        # Completed interview length, so readiness need not read the questions again.
        _ensure_column(conn, "mock_interview_records", "question_count", "INTEGER")
        _ensure_column(conn, "email_verifications", "display_name", "TEXT NOT NULL DEFAULT ''")
        # Job-specific mock interviews (added later; existing rows default to general practice).
        _ensure_column(conn, "mock_interview_records", "job_id", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "mock_interview_records", "job_title", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "mock_interview_records", "company", "TEXT NOT NULL DEFAULT ''")
    # Guardrail, approval, metrics and privacy tables (additive only).
    from .access import init_access_db
    from .ops_db import init_ops_db

    init_ops_db()
    # Sign-in access (Kairoz only / open), approvals, access requests and user details.
    init_access_db()
    from .campus_db import init_campus_db

    init_campus_db()


def create_mock_interview_session(
    user_email: str,
    *,
    region: str,
    accent: str,
    roles: tuple[str, ...],
    skills: tuple[str, ...],
    questions: list[dict[str, Any]],
    job_id: str = "",
    job_title: str = "",
    company: str = "",
) -> int:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        cursor = _execute(
            conn,
            """
            INSERT INTO mock_interview_records
            (user_email, status, region, accent, roles, skills, questions, answers, score, feedback,
             started_at, completed_at, created_at, updated_at, job_id, job_title, company)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                normalized,
                "in_progress",
                region,
                accent,
                _json_dump(list(roles)),
                _json_dump(list(skills)),
                _json_dump(questions),
                _json_dump([]),
                0,
                _json_dump({}),
                now,
                None,
                now,
                now,
                job_id,
                job_title,
                company,
            ),
        )
        return int(_lastrowid(conn, cursor))


def complete_mock_interview_session(
    user_email: str,
    session_id: int,
    *,
    answers: list[dict[str, Any]],
    score: int,
    feedback: dict[str, Any],
) -> dict[str, Any] | None:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        row = _fetchone(
            conn,
            "SELECT id FROM mock_interview_records WHERE id = ? AND user_email = ?",
            (session_id, normalized),
        )
        if not row:
            return None
        _execute(
            conn,
            """
            UPDATE mock_interview_records
            SET status = ?, answers = ?, score = ?, feedback = ?, completed_at = ?, updated_at = ?
            WHERE id = ? AND user_email = ?
            """,
            (
                "completed",
                _json_dump(answers),
                score,
                _json_dump(feedback),
                now,
                now,
                session_id,
                normalized,
            ),
        )
    return mock_interview_session(user_email, session_id)


def mock_interview_session(user_email: str, session_id: int) -> dict[str, Any] | None:
    normalized = normalize_email(user_email)
    with connection() as conn:
        row = _fetchone(
            conn,
            """
            SELECT id, user_email, status, region, accent, roles, skills, questions, answers, score,
                   feedback, started_at, completed_at, created_at, updated_at, job_id, job_title, company
            FROM mock_interview_records
            WHERE id = ? AND user_email = ?
            """,
            (session_id, normalized),
        )
    return _decode_mock_interview(row) if row else None


def latest_mock_interviews(user_email: str, limit: int = 3) -> list[dict[str, Any]]:
    normalized = normalize_email(user_email)
    with connection() as conn:
        rows = _fetchall(
            conn,
            """
            SELECT id, user_email, status, region, accent, roles, skills, questions, answers, score,
                   feedback, started_at, completed_at, created_at, updated_at, job_id, job_title, company
            FROM mock_interview_records
            WHERE user_email = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (normalized, limit),
        )
    return [_decode_mock_interview(row) for row in rows]


def mock_interview_question_history(user_email: str, session_limit: int = 200) -> list[dict[str, Any]]:
    """Return newest-first question history for one user across server restarts."""
    normalized = normalize_email(user_email)
    with connection() as conn:
        rows = _fetchall(
            conn,
            """
            SELECT questions
            FROM mock_interview_records
            WHERE user_email = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (normalized, max(1, min(session_limit, 1000))),
        )
    history: list[dict[str, Any]] = []
    for row in rows:
        value = row.get("questions")
        questions = json.loads(value) if isinstance(value, str) and value else value
        if isinstance(questions, list):
            history.extend(question for question in questions if isinstance(question, dict))
    return history


def count_mock_interviews_since(user_email: str, since: datetime) -> int:
    """Interview sessions this account started at or after ``since`` (weekly quota)."""
    return _count_started_since("mock_interview_records", user_email, since)


def count_mock_tests_since(user_email: str, since: datetime) -> int:
    """Mock tests this account started at or after ``since`` (weekly quota)."""
    return _count_started_since("mock_test_records", user_email, since)


def _count_started_since(table: str, user_email: str, since: datetime) -> int:
    if table not in {"mock_interview_records", "mock_test_records"}:
        raise ValueError(f"Unsupported table for usage counts: {table}")
    # Postgres compares TIMESTAMPTZ values; SQLite stores UTC ISO text in one
    # fixed format, so string comparison against the same format is ordered.
    boundary: Any = since.astimezone(timezone.utc) if IS_POSTGRES else _serialize_time(since)
    with connection() as conn:
        row = _fetchone(
            conn,
            f"SELECT COUNT(*) AS n FROM {table} WHERE user_email = ? AND started_at >= ?",
            (normalize_email(user_email), boundary),
        )
    return int((row or {}).get("n") or 0)


def save_user_profile(
    user_email: str,
    profile_payload: dict[str, Any],
    *,
    resume_path: str = "",
    resume_uri: str = "",
    resume_name: str = "",
) -> None:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    payload = _json_dump(profile_payload)
    with connection() as conn:
        row = _fetchone(conn, "SELECT id FROM user_profiles WHERE user_email = ?", (normalized,))
        if row:
            _execute(
                conn,
                """
                UPDATE user_profiles
                SET profile_payload = ?,
                    resume_path = CASE WHEN ? = '' THEN resume_path ELSE ? END,
                    resume_uri = CASE WHEN ? = '' THEN resume_uri ELSE ? END,
                    resume_name = CASE WHEN ? = '' THEN resume_name ELSE ? END,
                    updated_at = ?
                WHERE user_email = ?
                """,
                (
                    payload,
                    resume_path,
                    resume_path,
                    resume_uri,
                    resume_uri,
                    resume_name,
                    resume_name,
                    now,
                    normalized,
                ),
            )
            return
        _execute(
            conn,
            """
            INSERT INTO user_profiles
            (user_email, profile_payload, resume_path, resume_uri, resume_name, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (normalized, payload, resume_path, resume_uri, resume_name, now, now),
        )


def user_profile(user_email: str) -> dict[str, Any] | None:
    normalized = normalize_email(user_email)
    with connection() as conn:
        row = _fetchone(
            conn,
            """
            SELECT user_email, profile_payload, resume_path, resume_uri, resume_name, created_at, updated_at
            FROM user_profiles
            WHERE user_email = ?
            """,
            (normalized,),
        )
    if not row:
        return None
    if isinstance(row.get("profile_payload"), str):
        row["profile_payload"] = json.loads(row["profile_payload"])
    return row


def ensure_user(email: str) -> None:
    normalized = normalize_email(email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        row = _fetchone(conn, "SELECT id FROM users WHERE email = ?", (normalized,))
        if row:
            _execute(conn, "UPDATE users SET last_login_at = ? WHERE email = ?", (now, normalized))
            return
        pending = _fetchone(conn, "SELECT display_name FROM email_verifications WHERE email = ?", (normalized,))
        name = str((pending or {}).get("display_name") or "")
        _execute(conn, "INSERT INTO users (email, created_at, last_login_at, display_name) VALUES (?, ?, ?, ?)",
                 (normalized, now, now, name))


def clean_display_name(value: str) -> str:
    """A person's name as typed, trimmed: letters, spaces, dots, apostrophes and hyphens."""
    text = " ".join(str(value or "").split())[:80]
    return text if re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .'’-])*", text) else ""


def account_name(email: str) -> str:
    normalized = normalize_email(email)
    with connection() as conn:
        row = _fetchone(conn, "SELECT display_name FROM users WHERE email = ?", (normalized,))
        if row and row.get("display_name"):
            return str(row["display_name"])
        pending = _fetchone(conn, "SELECT display_name FROM email_verifications WHERE email = ?", (normalized,))
    return str((pending or {}).get("display_name") or "")


def set_account_name(email: str, name: str) -> str:
    """Save the account's display name (users row, or the pending registration)."""
    normalized = normalize_email(email)
    cleaned = clean_display_name(name)
    if not cleaned:
        raise ValueError("Enter your name using letters only.")
    with connection() as conn:
        row = _fetchone(conn, "SELECT id FROM users WHERE email = ?", (normalized,))
        if row:
            _execute(conn, "UPDATE users SET display_name = ? WHERE email = ?", (cleaned, normalized))
        pending = _fetchone(conn, "SELECT id FROM email_verifications WHERE email = ?", (normalized,))
        if pending:
            _execute(conn, "UPDATE email_verifications SET display_name = ? WHERE email = ?", (cleaned, normalized))
        elif not row:
            now = _serialize_time(utcnow())
            _execute(conn, "INSERT INTO email_verifications (email, status, provider, requested_at, display_name) VALUES (?, ?, ?, ?, ?)",
                     (normalized, "pending", "local", now, cleaned))
    return cleaned


def save_otp(email: str, code_hash: str, expires_at: datetime) -> None:
    normalized = normalize_email(email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        _execute(conn, "UPDATE otp_codes SET consumed = ? WHERE email = ? AND consumed = ?", (True, normalized, False))
        _execute(
            conn,
            "INSERT INTO otp_codes (email, code_hash, expires_at, consumed, created_at) VALUES (?, ?, ?, ?, ?)",
            (normalized, code_hash, _serialize_time(expires_at), False, now),
        )


def consume_valid_otp(email: str, code_hash: str) -> bool:
    normalized = normalize_email(email)
    with connection() as conn:
        row = _fetchone(
            conn,
            """
            SELECT id, expires_at FROM otp_codes
            WHERE email = ? AND code_hash = ? AND consumed = ?
            ORDER BY created_at DESC
            """,
            (normalized, code_hash, False),
        )
        if not row or _parse_time(row["expires_at"]) < utcnow():
            return False
        _execute(conn, "UPDATE otp_codes SET consumed = ? WHERE id = ?", (True, row["id"]))
    ensure_user(normalized)
    return True


def save_email_verification(email: str, status: str, *, detail: str = "", provider: str = "ses") -> None:
    normalized = normalize_email(email)
    now = _serialize_time(utcnow())
    verified_at = now if status.lower() in {"success", "verified"} else None
    with connection() as conn:
        row = _fetchone(conn, "SELECT id FROM email_verifications WHERE email = ?", (normalized,))
        if row:
            if verified_at:
                _execute(
                    conn,
                    """
                    UPDATE email_verifications
                    SET status = ?, provider = ?, last_checked_at = ?,
                        verified_at = ?, detail = ?
                    WHERE email = ?
                    """,
                    (status, provider, now, verified_at, detail, normalized),
                )
            else:
                _execute(
                    conn,
                    """
                    UPDATE email_verifications
                    SET status = ?, provider = ?, last_checked_at = ?, detail = ?
                    WHERE email = ?
                    """,
                    (status, provider, now, detail, normalized),
                )
            return
        _execute(
            conn,
            """
            INSERT INTO email_verifications
            (email, status, provider, requested_at, verified_at, last_checked_at, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (normalized, status, provider, now, verified_at, now, detail),
        )


def email_verification(email: str) -> dict[str, Any] | None:
    normalized = normalize_email(email)
    with connection() as conn:
        return _fetchone(
            conn,
            """
            SELECT email, status, provider, requested_at, verified_at, last_checked_at, detail
            FROM email_verifications
            WHERE email = ?
            """,
            (normalized,),
        )


def record_run(user_email: str, result: dict[str, Any]) -> int:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    summary = result.get("application_summary", {})
    with connection() as conn:
        cursor = _execute(
            conn,
            """
            INSERT INTO run_records
            (user_email, trigger, ats_score, job_count, application_summary, output_dir, generated_at, payload, created_at, profile_summary)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                normalized,
                result.get("trigger", "manual"),
                result.get("ats_report", {}).get("score", 0),
                len(result.get("jobs", [])),
                _json_dump(summary),
                result.get("output_dir", ""),
                result.get("generated_at", now),
                _json_dump(result),
                now,
                _json_dump(run_profile_summary(result)),
            ),
        )
        run_id = _lastrowid(conn, cursor)
        for application in result.get("applications", []):
            job = application.get("job", {})
            _execute(
                conn,
                """
                INSERT INTO application_records
                (run_id, user_email, portal, title, company, status, recruiter_email, job_url, detail, draft_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    normalized,
                    job.get("portal", ""),
                    job.get("title", ""),
                    job.get("company", ""),
                    application.get("status", ""),
                    job.get("recruiter_email", ""),
                    job.get("url", ""),
                    application.get("detail", ""),
                    application.get("draft_path", ""),
                    now,
                ),
            )
    return int(run_id)


def mark_own_resume(run_id: int, own: bool) -> None:
    with connection() as conn:
        _execute(conn, "UPDATE run_records SET own_resume = ? WHERE id = ?", (1 if own else 0, int(run_id)))


def run_profile_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Who a run was for: name, email, roles, locations, experience, job area and resume file."""
    search = result.get("_search_profile") or {}
    config = search.get("config") or {}
    profile = config.get("profile") or (result.get("_config_snapshot") or {}).get("profile") or {}

    def joined(value: Any) -> str:
        return ", ".join(str(item) for item in value if item) if isinstance(value, (list, tuple)) else str(value or "")

    return {
        "name": str(profile.get("name") or ""),
        "email": str(profile.get("email") or ""),
        "target_roles": joined(profile.get("target_roles")),
        "locations": joined(profile.get("locations")),
        "experience_years": float(profile.get("experience_years") or 0),
        "job_area": str(profile.get("job_area") or ""),
        "resume_name": str(search.get("resume_name") or ""),
        "can_reuse": bool(config and (search.get("resume_path") or search.get("resume_uri"))),
    }


def run_history(user_email: str, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """Runs of one account, newest first, without the (large) payloads.

    Runs recorded before profile summaries existed get theirs from the payload once.
    """
    normalized = normalize_email(user_email)
    with connection() as conn:
        rows = _fetchall(
            conn,
            """
            SELECT id, trigger, ats_score, job_count, generated_at, created_at, profile_summary
            FROM run_records
            WHERE user_email = ?
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (normalized, int(limit), int(offset)),
        )
        for row in rows:
            raw = row.get("profile_summary")
            if raw:
                row["profile_summary"] = json.loads(raw) if isinstance(raw, str) else raw
                continue
            payload_row = _fetchone(conn, "SELECT payload FROM run_records WHERE id = ?", (row["id"],))
            payload = (payload_row or {}).get("payload")
            payload = json.loads(payload) if isinstance(payload, str) else dict(payload or {})
            row["profile_summary"] = run_profile_summary(payload)
            _execute(conn, "UPDATE run_records SET profile_summary = ? WHERE id = ?", (_json_dump(row["profile_summary"]), row["id"]))
    return rows


def count_runs(user_email: str) -> int:
    with connection() as conn:
        row = _fetchone(conn, "SELECT COUNT(*) AS n FROM run_records WHERE user_email = ?", (normalize_email(user_email),))
    return int((row or {}).get("n") or 0)


def active_run_id(user_email: str) -> int | None:
    """The run the dashboard shows (see users.active_run_id)."""
    with connection() as conn:
        row = _fetchone(conn, "SELECT active_run_id FROM users WHERE email = ?", (normalize_email(user_email),))
    value = (row or {}).get("active_run_id")
    return None if value is None else int(value)


def set_active_run(user_email: str, run_id: int | None) -> None:
    with connection() as conn:
        _execute(conn, "UPDATE users SET active_run_id = ? WHERE email = ?",
                 (None if run_id is None else int(run_id), normalize_email(user_email)))


def clear_user_profile(user_email: str) -> None:
    """Empty the Run & profile form. Runs, their files and the daily schedule stay.

    The row is kept (empty), so the form is not refilled from the daily schedule's copy.
    """
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        row = _fetchone(conn, "SELECT id FROM user_profiles WHERE user_email = ?", (normalized,))
        if row:
            _execute(conn, """UPDATE user_profiles SET profile_payload = ?, resume_path = '', resume_uri = '', resume_name = '',
                              updated_at = ? WHERE user_email = ?""", (_json_dump({}), now, normalized))
        else:
            _execute(conn, """INSERT INTO user_profiles (user_email, profile_payload, resume_path, resume_uri, resume_name, created_at, updated_at)
                              VALUES (?, ?, '', '', '', ?, ?)""", (normalized, _json_dump({}), now, now))


def latest_runs(user_email: str, limit: int = 10) -> list[dict[str, Any]]:
    normalized = normalize_email(user_email)
    with connection() as conn:
        rows = _fetchall(
            conn,
            """
            SELECT id, user_email, trigger, ats_score, job_count, application_summary, output_dir, generated_at, payload, created_at
            FROM run_records
            WHERE user_email = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (normalized, limit),
        )
    return [_decode_row(row) for row in rows]


def run_for_user(user_email: str, run_id: int) -> dict[str, Any] | None:
    normalized = normalize_email(user_email)
    with connection() as conn:
        row = _fetchone(
            conn,
            """
            SELECT id, user_email, trigger, ats_score, job_count, application_summary, output_dir, generated_at, payload, created_at
            FROM run_records
            WHERE user_email = ? AND id = ?
            """,
            (normalized, int(run_id)),
        )
    return _decode_row(row) if row else None


def mutate_run_payload(user_email: str, run_id: int, mutator) -> dict[str, Any] | None:
    """Atomically update one private run payload within this application process."""
    normalized = normalize_email(user_email)
    with _run_payload_lock, connection() as conn:
        row = _fetchone(conn, "SELECT payload FROM run_records WHERE user_email = ? AND id = ?", (normalized, int(run_id)))
        if not row:
            return None
        raw = row.get("payload")
        payload = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
        updated = mutator(payload) or payload
        _execute(conn, "UPDATE run_records SET payload = ? WHERE user_email = ? AND id = ?", (_json_dump(updated), normalized, int(run_id)))
        return updated


def save_schedule(
    user_email: str,
    *,
    daily_at: str,
    timezone_name: str,
    resume_path: str,
    resume_uri: str,
    config_payload: dict[str, Any],
    next_run_at: str,
) -> None:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    payload = _json_dump(config_payload)
    with connection() as conn:
        row = _fetchone(conn, "SELECT id FROM scheduler_records WHERE user_email = ?", (normalized,))
        if row:
            _execute(
                conn,
                """
                UPDATE scheduler_records
                SET active = ?, daily_at = ?, timezone = ?, resume_path = ?, resume_uri = ?,
                    config_payload = ?, next_run_at = ?, last_error = ?, updated_at = ?
                WHERE user_email = ?
                """,
                (True, daily_at, timezone_name, resume_path, resume_uri, payload, next_run_at, None, now, normalized),
            )
            return
        _execute(
            conn,
            """
            INSERT INTO scheduler_records
            (user_email, active, daily_at, timezone, resume_path, resume_uri, config_payload,
             next_run_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (normalized, True, daily_at, timezone_name, resume_path, resume_uri, payload, next_run_at, now, now),
        )


def disable_schedule(user_email: str) -> None:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        _execute(conn, "UPDATE scheduler_records SET active = ?, updated_at = ? WHERE user_email = ?", (False, now, normalized))


def update_schedule_status(
    user_email: str,
    *,
    next_run_at: str | None = None,
    last_run_at: str | None = None,
    last_error: str | None = None,
    last_result: dict[str, Any] | None = None,
) -> None:
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    assignments = ["updated_at = ?"]
    params: list[Any] = [now]
    if next_run_at is not None:
        assignments.append("next_run_at = ?")
        params.append(next_run_at)
    if last_run_at is not None:
        assignments.append("last_run_at = ?")
        params.append(last_run_at)
    if last_error is not None:
        assignments.append("last_error = ?")
        params.append(last_error)
    if last_result is not None:
        assignments.append("last_result = ?")
        params.append(_json_dump(last_result))
    params.append(normalized)
    with connection() as conn:
        _execute(conn, f"UPDATE scheduler_records SET {', '.join(assignments)} WHERE user_email = ?", tuple(params))


def active_schedules(limit: int = 10) -> list[dict[str, Any]]:
    with connection() as conn:
        rows = _fetchall(
            conn,
            """
            SELECT user_email, active, daily_at, timezone, resume_path, resume_uri, config_payload,
                   next_run_at, last_run_at, last_error, last_result, created_at, updated_at
            FROM scheduler_records
            WHERE active = ?
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            (True, limit),
        )
    return [_decode_schedule(row) for row in rows]


def schedule_for_user(user_email: str) -> dict[str, Any] | None:
    normalized = normalize_email(user_email)
    with connection() as conn:
        row = _fetchone(
            conn,
            """
            SELECT user_email, active, daily_at, timezone, resume_path, resume_uri, config_payload,
                   next_run_at, last_run_at, last_error, last_result, created_at, updated_at
            FROM scheduler_records
            WHERE user_email = ?
            """,
            (normalized,),
        )
    return _decode_schedule(row) if row else None


def _execute(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> Any:
    return conn.execute(_sql(sql), _params(params))


def _fetchone(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> Any:
    cursor = _execute(conn, sql, params)
    row = cursor.fetchone()
    return _row_to_dict(row) if row else None


def _fetchall(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    return [_row_to_dict(row) for row in _execute(conn, sql, params).fetchall()]


def _sql(sql: str) -> str:
    return sql.replace("?", "%s") if IS_POSTGRES else sql


def _params(params: tuple[Any, ...]) -> tuple[Any, ...]:
    if IS_POSTGRES:
        from psycopg.types.json import Jsonb

        return tuple(Jsonb(json.loads(value)) if _looks_like_json(value) else value for value in params)
    return tuple(int(value) if isinstance(value, bool) else value for value in params)


def _lastrowid(conn: Any, cursor: Any) -> int:
    if IS_POSTGRES:
        return _fetchone(conn, "SELECT LASTVAL() AS id")["id"]
    return cursor.lastrowid


def _row_to_dict(row: Any) -> dict[str, Any]:
    if isinstance(row, sqlite3.Row):
        return dict(row)
    return dict(row)


def _decode_row(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("application_summary", "payload"):
        value = row.get(key)
        if isinstance(value, str):
            row[key] = json.loads(value)
    return row


def _decode_schedule(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("config_payload", "last_result"):
        value = row.get(key)
        if isinstance(value, str) and value:
            row[key] = json.loads(value)
    return row


MOCK_TEST_COLUMNS = (
    "id, user_email, status, run_id, job_id, job_title, company, test_length AS length, difficulty, topics, questions, "
    "answers, score, total, score_percent AS percent, scorecard, time_limit_seconds, started_at, completed_at, "
    "created_at, updated_at"
)


def create_mock_test(
    user_email: str,
    *,
    run_id: int | None,
    job_id: str,
    job_title: str,
    company: str,
    length: str,
    difficulty: str,
    topics: list[str],
    questions: list[dict[str, Any]],
    time_limit_seconds: int,
) -> int:
    """Store a new test with its answer key; only the server ever reads the key."""
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        cursor = _execute(
            conn,
            """
            INSERT INTO mock_test_records
            (user_email, status, run_id, job_id, job_title, company, test_length, difficulty, topics, questions, answers,
             score, total, score_percent, scorecard, time_limit_seconds, started_at, completed_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                normalized, "in_progress", run_id, job_id, job_title, company, length, difficulty,
                _json_dump(topics), _json_dump(questions), _json_dump({}), 0, len(questions), 0.0,
                _json_dump({}), int(time_limit_seconds), now, None, now, now,
            ),
        )
        return int(_lastrowid(conn, cursor))


def mock_test_record(user_email: str, test_id: int) -> dict[str, Any] | None:
    normalized = normalize_email(user_email)
    with connection() as conn:
        row = _fetchone(
            conn,
            f"SELECT {MOCK_TEST_COLUMNS} FROM mock_test_records WHERE id = ? AND user_email = ?",
            (test_id, normalized),
        )
    return _decode_mock_test(row) if row else None


def complete_mock_test(
    user_email: str,
    test_id: int,
    *,
    answers: dict[str, Any],
    scorecard: dict[str, Any],
) -> dict[str, Any] | None:
    """Mark a test completed exactly once; a second submission changes nothing."""
    normalized = normalize_email(user_email)
    now = _serialize_time(utcnow())
    with connection() as conn:
        _execute(
            conn,
            """
            UPDATE mock_test_records
            SET status = ?, answers = ?, score = ?, total = ?, score_percent = ?, scorecard = ?, completed_at = ?, updated_at = ?
            WHERE id = ? AND user_email = ? AND status = ?
            """,
            (
                "completed", _json_dump(answers), int(scorecard.get("score", 0)), int(scorecard.get("total", 0)),
                float(scorecard.get("percent", 0.0)), _json_dump(scorecard), now, now, test_id, normalized, "in_progress",
            ),
        )
    return mock_test_record(user_email, test_id)


def latest_mock_tests(user_email: str, limit: int = 10, *, completed_only: bool = True) -> list[dict[str, Any]]:
    normalized = normalize_email(user_email)
    status_clause = "AND status = 'completed'" if completed_only else ""
    with connection() as conn:
        rows = _fetchall(
            conn,
            f"""
            SELECT {MOCK_TEST_COLUMNS} FROM mock_test_records
            WHERE user_email = ? {status_clause}
            ORDER BY id DESC
            LIMIT ?
            """,
            (normalized, limit),
        )
    return [_decode_mock_test(row) for row in rows]


def mock_test_question_history(user_email: str, test_limit: int = 50) -> set[str]:
    """Question ids already shown to this user, used to prefer fresh questions."""
    seen: set[str] = set()
    for record in latest_mock_tests(user_email, limit=test_limit, completed_only=False):
        seen.update(str(item.get("id")) for item in record.get("questions") or [] if isinstance(item, dict))
    return seen


def best_mock_test_percent(user_email: str, job_id: str, *, exclude_id: int | None = None) -> float | None:
    normalized = normalize_email(user_email)
    with connection() as conn:
        rows = _fetchall(
            conn,
            "SELECT id, score_percent FROM mock_test_records WHERE user_email = ? AND job_id = ? AND status = 'completed'",
            (normalized, job_id),
        )
    values = [float(row["score_percent"]) for row in rows if exclude_id is None or int(row["id"]) != exclude_id]
    return max(values) if values else None


def _decode_mock_test(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("topics", "questions", "answers", "scorecard"):
        value = row.get(key)
        if isinstance(value, str) and value:
            row[key] = json.loads(value)
    for key in ("started_at", "completed_at", "created_at", "updated_at"):
        value = row.get(key)
        if value is not None and not isinstance(value, str):
            row[key] = _serialize_time(value)
    return row


def _decode_mock_interview(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("roles", "skills", "questions", "answers", "feedback"):
        value = row.get(key)
        if isinstance(value, str) and value:
            row[key] = json.loads(value)
    return row


def _ensure_column(conn: Any, table: str, column: str, definition: str) -> None:
    try:
        if IS_POSTGRES:
            _execute(conn, f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {definition}")
            return
        columns = _fetchall(conn, f"PRAGMA table_info({table})")
        if any(row.get("name") == column for row in columns):
            return
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    except Exception:
        # Existing deployments should continue to boot even if a best-effort
        # compatibility migration is unnecessary for the current schema.
        return


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _looks_like_json(value: Any) -> bool:
    return isinstance(value, str) and value[:1] in {"{", "["}


def _serialize_time(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _parse_time(value: Any) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed
