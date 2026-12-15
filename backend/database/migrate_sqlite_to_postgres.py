"""
Safe, non-destructive SQLite -> Supabase PostgreSQL data migration utility.

Usage:
    python -m backend.database.migrate_sqlite_to_postgres --dry-run
    python -m backend.database.migrate_sqlite_to_postgres

Safety guarantees:
- Opens the source SQLite database in read-only mode when possible and never
  deletes or modifies the original SQLite file.
- Wraps the PostgreSQL migration in a single transaction (all-or-nothing).
- Uses `ON CONFLICT DO NOTHING` so re-runs do not overwrite or duplicate data.
- Validates source vs target row counts before committing.
- Never prints full connection strings or credentials.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from backend.core.config import get_settings
from backend.database.db import parse_utc_datetime
from backend.database.pg_schema import POSTGRES_CORE_DDL_STATEMENTS


@dataclass(frozen=True)
class TableSpec:
    name: str
    columns: tuple[str, ...]
    bool_cols: frozenset[str] = frozenset()
    json_cols: frozenset[str] = frozenset()
    ts_cols: frozenset[str] = frozenset()


TABLE_SPECS: tuple[TableSpec, ...] = (
    TableSpec(
        name="users",
        columns=("id", "email", "password_hash", "full_name", "role", "is_active", "created_at"),
        bool_cols=frozenset({"is_active"}),
        ts_cols=frozenset({"created_at"}),
    ),
    TableSpec(
        name="password_reset_tokens",
        columns=("token", "user_id", "expires_at", "used", "created_at"),
        bool_cols=frozenset({"used"}),
        ts_cols=frozenset({"expires_at", "created_at"}),
    ),
    TableSpec(
        name="profiles",
        columns=(
            "id",
            "full_name",
            "email",
            "phone",
            "location",
            "summary",
            "education",
            "skills",
            "projects",
            "certifications",
            "experience",
            "preferences",
            "confirmed_fields",
            "notification_prefs",
            "created_at",
            "updated_at",
        ),
        json_cols=frozenset(
            {
                "education",
                "skills",
                "projects",
                "certifications",
                "experience",
                "preferences",
                "confirmed_fields",
                "notification_prefs",
            }
        ),
        ts_cols=frozenset({"created_at", "updated_at"}),
    ),
    TableSpec(
        name="resumes",
        columns=("id", "user_id", "file_path", "original_filename", "parsed_text", "parsed_data", "created_at"),
        json_cols=frozenset({"parsed_data"}),
        ts_cols=frozenset({"created_at"}),
    ),
    TableSpec(
        name="jobs",
        columns=(
            "id",
            "source",
            "external_id",
            "title",
            "company",
            "location",
            "work_mode",
            "description",
            "job_url",
            "requirements",
            "discovered_at",
            "last_verified_at",
        ),
        json_cols=frozenset({"requirements"}),
        ts_cols=frozenset({"discovered_at", "last_verified_at"}),
    ),
    TableSpec(
        name="job_matches",
        columns=(
            "id",
            "user_id",
            "job_id",
            "score",
            "matching_skills",
            "missing_skills",
            "weak_skills",
            "relevant_projects",
            "improvements",
            "recommendation",
            "explanation",
            "ai_mode",
            "created_at",
        ),
        json_cols=frozenset(
            {"matching_skills", "missing_skills", "weak_skills", "relevant_projects", "improvements"}
        ),
        ts_cols=frozenset({"created_at"}),
    ),
    TableSpec(
        name="applications",
        columns=(
            "id",
            "user_id",
            "job_id",
            "status",
            "cover_letter",
            "short_message",
            "answers",
            "project_highlights",
            "tailoring_tips",
            "approved_at",
            "submitted_at",
            "external_reference",
            "created_at",
            "updated_at",
        ),
        json_cols=frozenset({"answers", "project_highlights", "tailoring_tips"}),
        ts_cols=frozenset({"approved_at", "submitted_at", "created_at", "updated_at"}),
    ),
    TableSpec(
        name="application_events",
        columns=("id", "application_id", "user_id", "event_type", "details", "created_at"),
        json_cols=frozenset({"details"}),
        ts_cols=frozenset({"created_at"}),
    ),
    TableSpec(
        name="interviews",
        columns=(
            "id",
            "user_id",
            "target_role",
            "experience_level",
            "interview_type",
            "difficulty",
            "question_count",
            "focus_topics",
            "plan",
            "status",
            "overall_score",
            "report",
            "started_at",
            "completed_at",
        ),
        json_cols=frozenset({"focus_topics", "plan", "report"}),
        ts_cols=frozenset({"started_at", "completed_at"}),
    ),
    TableSpec(
        name="interview_questions",
        columns=("id", "interview_id", "question_text", "topic", "sequence_number", "is_followup", "created_at"),
        bool_cols=frozenset({"is_followup"}),
        ts_cols=frozenset({"created_at"}),
    ),
    TableSpec(
        name="interview_answers",
        columns=("id", "question_id", "interview_id", "user_id", "answer_text", "scores", "feedback", "created_at"),
        json_cols=frozenset({"scores", "feedback"}),
        ts_cols=frozenset({"created_at"}),
    ),
    TableSpec(
        name="notification_logs",
        columns=(
            "id",
            "user_id",
            "event_key",
            "event_type",
            "channel",
            "subject",
            "body",
            "status",
            "retry_count",
            "provider_reference",
            "sent_at",
            "created_at",
        ),
        ts_cols=frozenset({"sent_at", "created_at"}),
    ),
    TableSpec(
        name="demo_sessions",
        columns=("id", "email", "email_consent", "state", "request_count", "expires_at", "created_at"),
        bool_cols=frozenset({"email_consent"}),
        json_cols=frozenset({"state"}),
        ts_cols=frozenset({"expires_at", "created_at"}),
    ),
    TableSpec(
        name="scheduler_leases",
        columns=("job_name", "locked_until", "last_success_at", "last_status"),
        ts_cols=frozenset({"locked_until", "last_success_at"}),
    ),
    TableSpec(
        name="usage_metrics",
        columns=(
            "id",
            "actor_type",
            "actor_id",
            "operation",
            "ai_mode",
            "tokens_estimated",
            "success",
            "error_message",
            "created_at",
        ),
        bool_cols=frozenset({"success"}),
        ts_cols=frozenset({"created_at"}),
    ),
)


def _convert_value(spec: TableSpec, col: str, raw: Any) -> Any:
    if col in spec.bool_cols:
        return bool(raw) if raw is not None else False
    if col in spec.json_cols:
        if raw is None:
            return None
        if isinstance(raw, (dict, list)):
            return Jsonb(raw)
        if isinstance(raw, str):
            stripped = raw.strip()
            if not stripped:
                return Jsonb({})
            return Jsonb(json.loads(stripped))
        return Jsonb(raw)
    if col in spec.ts_cols:
        return parse_utc_datetime(raw)
    return raw


def migrate_sqlite_to_postgres(
    *,
    sqlite_path: Path,
    database_url: str,
    dry_run: bool = False,
    init_schema: bool = True,
) -> dict[str, dict[str, int]]:
    """
    Copy all rows from `sqlite_path` to `database_url` inside a transaction.

    Returns per-table summary: `{table: {"source": int, "inserted": int, "target_after": int}}`.
    """
    if not sqlite_path.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {sqlite_path}")
    if not database_url.strip():
        raise ValueError("DATABASE_URL is empty. Provide --database-url or set DATABASE_URL.")

    sqlite_uri = f"file:{sqlite_path.resolve()}?mode=ro"
    src_conn = sqlite3.connect(sqlite_uri, uri=True)
    src_conn.row_factory = sqlite3.Row

    summary: dict[str, dict[str, int]] = {}
    try:
        existing_tables = {
            r["name"]
            for r in src_conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }

        if dry_run:
            for spec in TABLE_SPECS:
                count = (
                    src_conn.execute(f"SELECT COUNT(*) AS c FROM {spec.name}").fetchone()["c"]
                    if spec.name in existing_tables
                    else 0
                )
                summary[spec.name] = {"source": count, "inserted": 0, "target_after": count}
            return summary

        with psycopg.connect(
            database_url,
            row_factory=dict_row,
            connect_timeout=15,
            prepare_threshold=None,
        ) as pg_conn:
            with pg_conn.transaction():
                if init_schema:
                    for stmt in POSTGRES_CORE_DDL_STATEMENTS:
                        pg_conn.execute(stmt)

                for spec in TABLE_SPECS:
                    if spec.name not in existing_tables:
                        target_count = pg_conn.execute(
                            f"SELECT COUNT(*) AS c FROM {spec.name}"
                        ).fetchone()["c"]
                        summary[spec.name] = {
                            "source": 0,
                            "inserted": 0,
                            "target_after": target_count,
                        }
                        continue

                    cols_sql = ", ".join(spec.columns)
                    src_rows = src_conn.execute(f"SELECT {cols_sql} FROM {spec.name}").fetchall()
                    placeholders = ", ".join(["%s"] * len(spec.columns))
                    insert_sql = (
                        f"INSERT INTO {spec.name} ({cols_sql}) VALUES ({placeholders}) "
                        "ON CONFLICT DO NOTHING"
                    )

                    inserted = 0
                    for row in src_rows:
                        params = tuple(_convert_value(spec, col, row[col]) for col in spec.columns)
                        cur = pg_conn.execute(insert_sql, params)
                        inserted += max(0, cur.rowcount or 0)

                    target_count = pg_conn.execute(
                        f"SELECT COUNT(*) AS c FROM {spec.name}"
                    ).fetchone()["c"]
                    if target_count < len(src_rows):
                        raise RuntimeError(
                            f"Row-count verification failed for {spec.name}: "
                            f"source={len(src_rows)}, target_after={target_count}"
                        )
                    summary[spec.name] = {
                        "source": len(src_rows),
                        "inserted": inserted,
                        "target_after": target_count,
                    }

        return summary
    finally:
        src_conn.close()


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Safely migrate local JobMate AI SQLite data to Supabase PostgreSQL."
    )
    parser.add_argument(
        "--sqlite-path",
        default=settings.DATABASE_PATH,
        help="Path to the source SQLite database file.",
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL") or settings.DATABASE_URL,
        help="Target PostgreSQL connection URI (defaults to DATABASE_URL).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect source SQLite row counts without connecting or writing to PostgreSQL.",
    )
    parser.add_argument(
        "--no-init-schema",
        action="store_true",
        help="Skip running CREATE TABLE IF NOT EXISTS statements before migrating rows.",
    )
    args = parser.parse_args(argv)

    summary = migrate_sqlite_to_postgres(
        sqlite_path=Path(args.sqlite_path),
        database_url=args.database_url,
        dry_run=args.dry_run,
        init_schema=not args.no_init_schema,
    )

    mode = "DRY RUN" if args.dry_run else "MIGRATION COMPLETE"
    print(f"=== JobMate AI SQLite -> PostgreSQL ({mode}) ===")
    for table, counts in summary.items():
        print(
            f"  {table:24s} source={counts['source']:5d}  "
            f"inserted={counts['inserted']:5d}  target_after={counts['target_after']:5d}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
