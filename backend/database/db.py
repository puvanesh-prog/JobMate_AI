"""
Unified dual-mode database manager supporting Supabase PostgreSQL (Psycopg 3)
and local SQLite fallback when `DATABASE_URL` is unset.

Every user-owned query explicitly filters by `user_id` to enforce server-side
row-level ownership in both local SQLite mode and privileged PostgreSQL mode.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import queue
import re
import sqlite3
import threading
from typing import Any, Iterator, Mapping, Sequence

import psycopg
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def parse_utc_datetime(value: str | datetime | None) -> datetime | None:
    """Normalize an ISO string or datetime object into a timezone-aware UTC datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if isinstance(value, str):
        normalized = value.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    raise TypeError(f"Unsupported timestamp value type: {type(value).__name__}")


def to_iso_str(value: str | datetime | None) -> str | None:
    """Convert a datetime or ISO string into a UTC ISO-8601 string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = parse_utc_datetime(value)
        return dt.isoformat() if dt is not None else None
    return str(value)


def is_postgres() -> bool:
    """Return True when DATABASE_URL is configured for PostgreSQL."""
    return get_settings().postgres_enabled


def translate_qmark_to_percent_s(sql: str, escape_percent: bool = False) -> str:
    """
    Safely translate SQLite-style `?` placeholders to Psycopg `%s` placeholders.

    Respects single-quoted string literals ('...'), double-quoted identifiers ("..."),
    PostgreSQL dollar-quoted strings ($tag$...$tag$), single-line comments (--...),
    and nested block comments (/* ... */) so `?` inside literals/comments is preserved.
    """
    out: list[str] = []
    i = 0
    n = len(sql)

    while i < n:
        ch = sql[i]

        # Single-quoted string literal (with '' escaping)
        if ch == "'":
            start = i
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(sql[start:i])
            continue

        # Double-quoted identifier (with "" escaping)
        if ch == '"':
            start = i
            i += 1
            while i < n:
                if sql[i] == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(sql[start:i])
            continue

        # Single-line comment -- ... \n
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            start = i
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            out.append(sql[start:i])
            continue

        # Block comment /* ... */ (supports PostgreSQL nesting)
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            start = i
            i += 2
            depth = 1
            while i < n and depth > 0:
                if sql[i] == "/" and i + 1 < n and sql[i + 1] == "*":
                    depth += 1
                    i += 2
                elif sql[i] == "*" and i + 1 < n and sql[i + 1] == "/":
                    depth -= 1
                    i += 2
                else:
                    i += 1
            out.append(sql[start:i])
            continue

        # Dollar-quoted string $tag$...$tag$
        if ch == "$":
            tag_match = re.match(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$", sql[i:])
            if tag_match:
                tag = tag_match.group(0)
                end_idx = sql.find(tag, i + len(tag))
                if end_idx != -1:
                    out.append(sql[i : end_idx + len(tag)])
                    i = end_idx + len(tag)
                    continue

        if ch == "?":
            out.append("%s")
            i += 1
            continue

        if escape_percent and ch == "%":
            next_ch = sql[i + 1] if i + 1 < n else ""
            if next_ch not in ("s", "(", "%"):
                out.append("%%")
                i += 1
                continue

        out.append(ch)
        i += 1

    return "".join(out)


class _PostgresConnectionWrapper:
    """Adapter exposing a sqlite3-compatible `.execute()` interface over Psycopg 3."""

    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def execute(
        self,
        sql: str,
        params: Sequence[Any] | Mapping[str, Any] | None = None,
    ) -> psycopg.Cursor[dict[str, Any]]:
        has_params = params is not None
        pg_sql = translate_qmark_to_percent_s(sql, escape_percent=has_params)
        if has_params:
            return self._conn.execute(pg_sql, params)
        return self._conn.execute(pg_sql)

    def executemany(
        self,
        sql: str,
        seq_of_params: Sequence[Sequence[Any] | Mapping[str, Any]],
    ) -> psycopg.Cursor[dict[str, Any]]:
        pg_sql = translate_qmark_to_percent_s(sql, escape_percent=True)
        cur = self._conn.cursor()
        cur.executemany(pg_sql, seq_of_params)
        return cur

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


class _PostgresPool:
    """Lightweight thread-safe connection pool for Psycopg 3 connections."""

    def __init__(self, dsn: str, connect_timeout: int, max_size: int = 8) -> None:
        self.dsn = dsn
        self.connect_timeout = connect_timeout
        self._pool: queue.LifoQueue[psycopg.Connection] = queue.LifoQueue(maxsize=max_size)

    def _new_connection(self) -> psycopg.Connection:
        return psycopg.connect(
            self.dsn,
            row_factory=dict_row,
            connect_timeout=self.connect_timeout,
            prepare_threshold=None,
        )

    def acquire(self) -> psycopg.Connection:
        while True:
            try:
                conn = self._pool.get_nowait()
            except queue.Empty:
                return self._new_connection()

            if conn.closed:
                continue
            try:
                if conn.info.transaction_status != TransactionStatus.IDLE:
                    conn.rollback()
                return conn
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass

    def release(self, conn: psycopg.Connection) -> None:
        if conn.closed:
            return
        try:
            if conn.info.transaction_status != TransactionStatus.IDLE:
                conn.rollback()
            self._pool.put_nowait(conn)
        except Exception:
            try:
                conn.close()
            except Exception:
                pass

    def close_all(self) -> None:
        while True:
            try:
                conn = self._pool.get_nowait()
            except queue.Empty:
                break
            try:
                conn.close()
            except Exception:
                pass


_POOL_LOCK = threading.Lock()
_POOLS: dict[tuple[str, int], _PostgresPool] = {}


def _get_pg_pool() -> _PostgresPool:
    settings = get_settings()
    key = (settings.DATABASE_URL, settings.DATABASE_CONNECT_TIMEOUT)
    with _POOL_LOCK:
        pool = _POOLS.get(key)
        if pool is None:
            pool = _PostgresPool(
                dsn=settings.DATABASE_URL,
                connect_timeout=settings.DATABASE_CONNECT_TIMEOUT,
            )
            _POOLS[key] = pool
        return pool


def close_db_pool() -> None:
    """Close all pooled PostgreSQL connections cleanly."""
    with _POOL_LOCK:
        pools = list(_POOLS.values())
        _POOLS.clear()
    for pool in pools:
        pool.close_all()


_SQLITE_DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    education TEXT NOT NULL DEFAULT '[]',
    skills TEXT NOT NULL DEFAULT '[]',
    projects TEXT NOT NULL DEFAULT '[]',
    certifications TEXT NOT NULL DEFAULT '[]',
    experience TEXT NOT NULL DEFAULT '[]',
    preferences TEXT NOT NULL DEFAULT '{}',
    confirmed_fields TEXT NOT NULL DEFAULT '[]',
    notification_prefs TEXT NOT NULL DEFAULT '{"email_enabled": true, "on_draft_ready": true, "on_submission": true, "on_discovery": false}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resumes (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    parsed_text TEXT NOT NULL DEFAULT '',
    parsed_data TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT 'Remote',
    work_mode TEXT NOT NULL DEFAULT 'remote',
    description TEXT NOT NULL,
    job_url TEXT NOT NULL DEFAULT '',
    requirements TEXT NOT NULL DEFAULT '{}',
    discovered_at TEXT NOT NULL,
    last_verified_at TEXT NOT NULL,
    UNIQUE(source, external_id)
);

CREATE TABLE IF NOT EXISTS job_matches (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    score INTEGER NOT NULL,
    matching_skills TEXT NOT NULL DEFAULT '[]',
    missing_skills TEXT NOT NULL DEFAULT '[]',
    weak_skills TEXT NOT NULL DEFAULT '[]',
    relevant_projects TEXT NOT NULL DEFAULT '[]',
    improvements TEXT NOT NULL DEFAULT '[]',
    recommendation TEXT NOT NULL DEFAULT 'review',
    explanation TEXT NOT NULL DEFAULT '',
    ai_mode TEXT NOT NULL DEFAULT 'fallback_sample',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS applications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'Drafting',
    cover_letter TEXT NOT NULL DEFAULT '',
    short_message TEXT NOT NULL DEFAULT '',
    answers TEXT NOT NULL DEFAULT '[]',
    project_highlights TEXT NOT NULL DEFAULT '[]',
    tailoring_tips TEXT NOT NULL DEFAULT '[]',
    approved_at TEXT,
    submitted_at TEXT,
    external_reference TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS application_events (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interviews (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_role TEXT NOT NULL,
    experience_level TEXT NOT NULL DEFAULT 'entry',
    interview_type TEXT NOT NULL DEFAULT 'mixed',
    difficulty TEXT NOT NULL DEFAULT 'medium',
    question_count INTEGER NOT NULL DEFAULT 5,
    focus_topics TEXT NOT NULL DEFAULT '[]',
    plan TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'in_progress',
    overall_score REAL,
    report TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS interview_questions (
    id TEXT PRIMARY KEY,
    interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,
    topic TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    is_followup INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interview_answers (
    id TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES interview_questions(id) ON DELETE CASCADE,
    interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    answer_text TEXT NOT NULL,
    scores TEXT NOT NULL DEFAULT '{}',
    feedback TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_key TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'email',
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    provider_reference TEXT NOT NULL DEFAULT '',
    sent_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS demo_sessions (
    id TEXT PRIMARY KEY,
    email TEXT,
    email_consent INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL DEFAULT '{}',
    request_count INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scheduler_leases (
    job_name TEXT PRIMARY KEY,
    locked_until TEXT,
    last_success_at TEXT,
    last_status TEXT NOT NULL DEFAULT 'idle'
);

CREATE TABLE IF NOT EXISTS usage_metrics (
    id TEXT PRIMARY KEY,
    actor_type TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    ai_mode TEXT NOT NULL,
    tokens_estimated INTEGER NOT NULL DEFAULT 0,
    success INTEGER NOT NULL DEFAULT 1,
    error_message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    settings = get_settings()
    path = Path(settings.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _init_sqlite_db() -> None:
    db_path = get_db_path()
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    try:
        conn.executescript(_SQLITE_DDL)
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create database tables if they do not exist for the configured backend."""
    if is_postgres():
        from backend.database.pg_schema import POSTGRES_CORE_DDL_STATEMENTS

        with get_conn() as conn:
            for stmt in POSTGRES_CORE_DDL_STATEMENTS:
                conn.execute(stmt)
        logger.info("Initialized PostgreSQL schema (%s)", get_settings().redacted_database_target())
        return

    _init_sqlite_db()


@contextmanager
def get_conn() -> Iterator[Any]:
    """
    Yield a database connection configured with dict-like row access.

    Uses PostgreSQL (Psycopg 3) when `DATABASE_URL` is configured, or falls back
    to local SQLite when `DATABASE_URL` is empty. Commits on success and rolls
    back on exception.
    """
    if is_postgres():
        pool = _get_pg_pool()
        raw_conn = pool.acquire()
        wrapper = _PostgresConnectionWrapper(raw_conn)
        try:
            yield wrapper
            raw_conn.commit()
        except Exception:
            try:
                raw_conn.rollback()
            except Exception:
                pass
            raise
        finally:
            pool.release(raw_conn)
        return

    settings = get_settings()
    db_path = get_db_path()
    conn = sqlite3.connect(
        str(db_path),
        timeout=float(settings.DATABASE_CONNECT_TIMEOUT),
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(f"PRAGMA busy_timeout = {int(settings.DATABASE_CONNECT_TIMEOUT * 1000)};")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def dumps_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def loads_json(raw: Any, default: Any) -> Any:
    if raw is None or raw == "":
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default
