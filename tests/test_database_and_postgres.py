"""Database layer, PostgreSQL compatibility, config validation, and migration tests."""

from contextlib import contextmanager
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import sqlite3
import uuid

from psycopg.pq import TransactionStatus
import pytest

from backend.core.config import Settings, get_settings
from backend.core.logging_config import RequestContextFilter
from backend.database.db import (
    close_db_pool,
    dumps_json,
    get_conn,
    init_db,
    is_postgres,
    loads_json,
    parse_utc_datetime,
    to_iso_str,
    translate_qmark_to_percent_s,
    utc_now_iso,
)
from backend.database.migrate_sqlite_to_postgres import migrate_sqlite_to_postgres
from backend.database.pg_schema import POSTGRES_CORE_DDL_STATEMENTS


# ---------------------------------------------------------------------------
# SQLite Database Mechanics & Constraints
# ---------------------------------------------------------------------------
def test_sqlite_dict_access_commit_rollback_and_constraints():
    assert is_postgres() is False

    uid = str(uuid.uuid4())
    now = utc_now_iso()

    # Commit succeeds and supports dictionary-style row access
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at)
            VALUES (?, ?, ?, ?, 'user', TRUE, ?)
            """,
            (uid, "dbtest@example.com", "hash", "DB Test", now),
        )
        row = conn.execute("SELECT id, email, is_active FROM users WHERE id = ?", (uid,)).fetchone()
        assert row["id"] == uid
        assert row["email"] == "dbtest@example.com"
        assert dict(row)["email"] == "dbtest@example.com"

    # Rollback reverts partial writes on exception
    with pytest.raises(RuntimeError, match="boom"):
        with get_conn() as conn:
            conn.execute("UPDATE users SET full_name = ? WHERE id = ?", ("Rolled Back", uid))
            raise RuntimeError("boom")

    with get_conn() as conn:
        row = conn.execute("SELECT full_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert row["full_name"] == "DB Test"

    # Unique constraint enforced on users.email
    with pytest.raises(sqlite3.IntegrityError):
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at)
                VALUES (?, ?, ?, ?, 'user', TRUE, ?)
                """,
                (str(uuid.uuid4()), "dbtest@example.com", "hash2", "Dup", now),
            )

    # Foreign key constraint enforced on resumes.user_id
    with pytest.raises(sqlite3.IntegrityError):
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO resumes (id, user_id, file_path, original_filename, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), "nonexistent-user-id", "/tmp/r.txt", "r.txt", now),
            )


# ---------------------------------------------------------------------------
# SQL Translation, JSONB, Timestamp & Config Validation
# ---------------------------------------------------------------------------
def test_translate_qmark_preserves_quotes_and_comments():
    sql = (
        "SELECT 'Why?' AS q, \"col?\" FROM t "
        "-- trailing ? comment\n"
        "/* nested /* ? */ comment */ "
        "WHERE a = ? AND b = $tag$keep ? here$tag$ AND c = ?"
    )
    translated = translate_qmark_to_percent_s(sql)
    assert "'Why?'" in translated
    assert '"col?"' in translated
    assert "-- trailing ? comment" in translated
    assert "/* nested /* ? */ comment */" in translated
    assert "$tag$keep ? here$tag$" in translated
    assert translated.endswith("WHERE a = %s AND b = $tag$keep ? here$tag$ AND c = %s")

    like_sql = "SELECT * FROM jobs WHERE title LIKE '%python%' AND source = ?"
    assert translate_qmark_to_percent_s(like_sql, escape_percent=True) == (
        "SELECT * FROM jobs WHERE title LIKE '%python%' AND source = %s"
    )
    pct_outside = "SELECT 100 % 7, ? FROM t"
    assert translate_qmark_to_percent_s(pct_outside, escape_percent=True) == "SELECT 100 %% 7, %s FROM t"


def test_json_and_utc_timestamp_helpers():
    # JSONB in Psycopg 3 returns dict/list directly; SQLite returns str
    assert loads_json({"a": 1}, {}) == {"a": 1}
    assert loads_json(["Python"], []) == ["Python"]
    assert loads_json('["FastAPI"]', []) == ["FastAPI"]
    assert loads_json("", []) == []
    assert loads_json(None, {}) == {}

    dt_utc = datetime(2026, 12, 15, 5, 30, 0, tzinfo=timezone.utc)
    dt_naive = datetime(2026, 12, 15, 5, 30, 0)
    assert parse_utc_datetime(dt_utc) == dt_utc
    assert parse_utc_datetime(dt_naive) == dt_utc
    assert parse_utc_datetime("2026-12-15T05:30:00Z") == dt_utc
    assert to_iso_str(dt_utc) == "2026-12-15T05:30:00+00:00"
    assert to_iso_str(None) is None


def test_database_url_validation_and_secret_redaction():
    with pytest.raises(ValueError, match="postgresql://"):
        Settings(DATABASE_URL="mysql://user:pass@localhost:3306/db")

    with pytest.raises(ValueError, match="incomplete"):
        Settings(DATABASE_URL="postgresql://missing-host")

    cfg = Settings(
        DATABASE_URL="postgresql://postgres.ref:SuperSecret%231@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
    )
    assert cfg.postgres_enabled is True
    redacted = cfg.redacted_database_target()
    assert "SuperSecret" not in redacted
    assert redacted == "postgresql://***@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"

    filt = RequestContextFilter()
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Failed connecting to postgresql://user:my_secret_pw@db.example.com:5432/postgres",
        args=(),
        exc_info=None,
    )
    filt.filter(rec)
    assert "my_secret_pw" not in rec.msg
    assert "[REDACTED]" in rec.msg


# ---------------------------------------------------------------------------
# Mocked Psycopg 3 Pool, Transaction Semantics & Schema Init
# ---------------------------------------------------------------------------
class _FakeInfo:
    def __init__(self) -> None:
        self.transaction_status = TransactionStatus.IDLE


class _FakeCursor:
    def __init__(self, rows=None, rowcount=1) -> None:
        self._rows = rows or []
        self.rowcount = rowcount

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _FakePgConnection:
    def __init__(self) -> None:
        self.closed = False
        self.info = _FakeInfo()
        self.executed: list[tuple[str, object]] = []
        self.commits = 0
        self.rollbacks = 0
        self.closes = 0

    def execute(self, sql: str, params=None):
        self.executed.append((sql, params))
        if "SELECT id, email" in sql:
            return _FakeCursor([{"id": "u1", "email": "pg@example.com"}])
        return _FakeCursor()

    def cursor(self):
        return self

    def executemany(self, sql: str, seq):
        self.executed.append((sql, list(seq)))

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = True
        self.closes += 1


def test_postgres_mode_pool_commit_rollback_and_init_db(monkeypatch):
    fake_conns: list[_FakePgConnection] = []

    def fake_connect(dsn, **kwargs):
        assert kwargs.get("connect_timeout") == 12
        assert kwargs.get("prepare_threshold") is None
        conn = _FakePgConnection()
        fake_conns.append(conn)
        return conn

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:secret@aws-0-us-east-1.pooler.supabase.com:5432/postgres?sslmode=require",
    )
    monkeypatch.setenv("DATABASE_CONNECT_TIMEOUT", "12")
    get_settings.cache_clear()
    close_db_pool()
    monkeypatch.setattr("backend.database.db.psycopg.connect", fake_connect)

    try:
        assert is_postgres() is True
        init_db()
        assert len(fake_conns) == 1
        assert len(fake_conns[0].executed) == len(POSTGRES_CORE_DDL_STATEMENTS)
        assert fake_conns[0].commits == 1
        assert fake_conns[0].closes == 0  # Returned to pool rather than closed

        # Second get_conn reuses the pooled connection and translates `?` -> `%s`
        with get_conn() as conn:
            row = conn.execute(
                "SELECT id, email FROM users WHERE email = ? AND is_active = TRUE",
                ("pg@example.com",),
            ).fetchone()
            assert row["id"] == "u1"
            assert row["email"] == "pg@example.com"

        assert len(fake_conns) == 1
        assert fake_conns[0].executed[-1][0] == "SELECT id, email FROM users WHERE email = %s AND is_active = TRUE"
        assert fake_conns[0].commits == 2

        # Exception rolls back without losing pooled connection
        with pytest.raises(ValueError, match="force rollback"):
            with get_conn() as conn:
                conn.execute("DELETE FROM users WHERE id = ?", ("u1",))
                raise ValueError("force rollback")
        assert fake_conns[0].rollbacks >= 1
    finally:
        close_db_pool()
        assert fake_conns[0].closes == 1
        monkeypatch.setenv("DATABASE_URL", "")
        get_settings.cache_clear()


# ---------------------------------------------------------------------------
# SQLite -> PostgreSQL Migration Utility Tests
# ---------------------------------------------------------------------------
def test_sqlite_to_postgres_migration_dry_run_and_mocked_transfer(tmp_path, monkeypatch):
    uid = str(uuid.uuid4())
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at)
            VALUES (?, ?, ?, ?, 'user', TRUE, ?)
            """,
            (uid, "mig@example.com", "pbkdf2_hash", "Migrated User", now),
        )
        conn.execute(
            """
            INSERT INTO profiles (id, full_name, email, skills, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (uid, "Migrated User", "mig@example.com", dumps_json(["Python", "PostgreSQL"]), now, now),
        )

    sqlite_file = Path(get_settings().DATABASE_PATH)
    dry_summary = migrate_sqlite_to_postgres(
        sqlite_path=sqlite_file,
        database_url="postgresql://user:pass@localhost:5432/testdb",
        dry_run=True,
    )
    assert dry_summary["users"]["source"] == 1
    assert dry_summary["profiles"]["source"] == 1
    assert dry_summary["users"]["inserted"] == 0

    class _MockTx:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    class _MockPgMigrationConn:
        def __init__(self) -> None:
            self.counts: dict[str, int] = {}
            self.inserts: list[tuple[str, tuple]] = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def transaction(self):
            return _MockTx()

        def execute(self, sql: str, params=None):
            if sql.startswith("INSERT INTO "):
                table = sql.split()[2]
                self.counts[table] = self.counts.get(table, 0) + 1
                self.inserts.append((table, params))
                return _FakeCursor(rowcount=1)
            if sql.startswith("SELECT COUNT(*) AS c FROM "):
                table = sql.split()[-1]
                return _FakeCursor([{"c": self.counts.get(table, 0)}])
            return _FakeCursor()

    mock_pg = _MockPgMigrationConn()
    monkeypatch.setattr(
        "backend.database.migrate_sqlite_to_postgres.psycopg.connect",
        lambda *args, **kwargs: mock_pg,
    )

    live_summary = migrate_sqlite_to_postgres(
        sqlite_path=sqlite_file,
        database_url="postgresql://user:pass@localhost:5432/testdb",
        dry_run=False,
        init_schema=True,
    )
    assert live_summary["users"]["inserted"] == 1
    assert live_summary["profiles"]["inserted"] == 1
    assert mock_pg.inserts[0][0] == "users"
    assert mock_pg.inserts[0][1][5] is True  # is_active converted to bool


# ---------------------------------------------------------------------------
# Live PostgreSQL Integration Test (Only runs when TEST_DATABASE_URL is set)
# ---------------------------------------------------------------------------
@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL not set; skipping live PostgreSQL integration test.",
)
def test_live_postgres_integration_end_to_end(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import app

    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    get_settings.cache_clear()
    close_db_pool()

    try:
        assert is_postgres() is True
        init_db()
        client = TestClient(app)

        unique_email = f"pg_it_{uuid.uuid4().hex[:8]}@example.com"
        signup = client.post(
            "/api/auth/signup",
            json={
                "full_name": "PG Integration User",
                "email": unique_email,
                "password": "StrongPass123!",
                "confirm_password": "StrongPass123!",
            },
        )
        assert signup.status_code == 201, signup.text
        headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

        prof = client.put(
            "/api/profile",
            headers=headers,
            json={"skills": ["Python", "PostgreSQL", "FastAPI"]},
        )
        assert prof.status_code == 200
        assert prof.json()["skills"] == ["Python", "PostgreSQL", "FastAPI"]

        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["database_backend"] == "postgresql"
    finally:
        close_db_pool()
        monkeypatch.setenv("DATABASE_URL", "")
        get_settings.cache_clear()
