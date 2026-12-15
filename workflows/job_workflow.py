"""
Job Discovery, Matching, and Application Preparation Workflow (PRD Section 13.2 & 15).

Graph flow:
  load_profile -> discover_jobs -> match_top_job -> (conditional)
    - if draft requested -> generate_draft -> await_human_approval -> END
    - else -> END

Also provides `run_scheduled_discovery` using a database lease lock so periodic
GitHub Actions / cron triggers remain idempotent and respect the configured interval.
"""

from datetime import datetime, timedelta, timezone
import logging
from typing import Any
import uuid

from backend.agents.application_agent import generate_application_draft
from backend.agents.job_discovery_agent import discover_and_save_jobs
from backend.agents.matching_agent import analyze_match
from backend.core.config import get_settings
from backend.database.db import get_conn, loads_json, parse_utc_datetime, utc_now_iso
from backend.services.email_service import email_service
from workflows.graph_engine import END, StateGraph

logger = logging.getLogger(__name__)


def _node_load_profile(state: dict[str, Any]) -> dict[str, Any]:
    user_id = state["user_id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ValueError(f"Profile not found for user_id={user_id}")
    candidate = {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "summary": row["summary"],
        "skills": loads_json(row["skills"], []),
        "projects": loads_json(row["projects"], []),
        "preferences": loads_json(row["preferences"], {}),
    }
    return {"candidate": candidate}


def _node_discover_jobs(state: dict[str, Any]) -> dict[str, Any]:
    result = discover_and_save_jobs(
        candidate=state["candidate"],
        query=state.get("query", "python"),
        limit=state.get("limit", 5),
        use_live_source=state.get("use_live_source", False),
    )
    return {"discovery": result, "jobs": result["jobs"]}


def _node_match_top_job(state: dict[str, Any]) -> dict[str, Any]:
    jobs = state.get("jobs") or []
    if not jobs:
        return {"top_job": None, "match": None}
    top_job = jobs[0]
    match = analyze_match(
        candidate=state["candidate"],
        job=top_job,
        resume_text=state.get("resume_text", ""),
        actor_type="workflow",
        actor_id=state["user_id"],
    )
    return {"top_job": top_job, "match": match.model_dump()}


def _route_after_match(state: dict[str, Any]) -> str:
    if state.get("prepare_draft") and state.get("top_job"):
        return "draft"
    return "done"


def _node_generate_draft(state: dict[str, Any]) -> dict[str, Any]:
    draft = generate_application_draft(
        candidate=state["candidate"],
        job=state["top_job"],
        custom_questions=["Why are you interested in this role?"],
        actor_type="workflow",
        actor_id=state["user_id"],
    )
    return {"draft": draft.model_dump(), "requires_human_approval": True}


def build_job_workflow():
    graph = StateGraph()
    graph.add_node("load_profile", _node_load_profile)
    graph.add_node("discover_jobs", _node_discover_jobs)
    graph.add_node("match_top_job", _node_match_top_job)
    graph.add_node("generate_draft", _node_generate_draft)

    graph.set_entry_point("load_profile")
    graph.add_edge("load_profile", "discover_jobs")
    graph.add_edge("discover_jobs", "match_top_job")
    graph.add_conditional_edges(
        "match_top_job",
        _route_after_match,
        {"draft": "generate_draft", "done": END},
    )
    graph.add_edge("generate_draft", END)
    return graph.compile()


job_workflow = build_job_workflow()


def run_scheduled_discovery(force: bool = False) -> dict[str, Any]:
    """
    Idempotent scheduled discovery worker with database lease lock.
    Respects `JOB_DISCOVERY_ENABLED` and `JOB_DISCOVERY_INTERVAL_MINUTES`.
    """
    settings = get_settings()
    if not settings.JOB_DISCOVERY_ENABLED and not force:
        return {"status": "disabled"}

    now = datetime.now(timezone.utc)
    lease_name = "job_discovery"

    with get_conn() as conn:
        lease = conn.execute(
            "SELECT * FROM scheduler_leases WHERE job_name = ?",
            (lease_name,),
        ).fetchone()

        if lease and not force:
            if lease["locked_until"]:
                locked_until = parse_utc_datetime(lease["locked_until"])
                if locked_until and locked_until > now:
                    return {"status": "skipped_locked"}
            if lease["last_success_at"]:
                last_ok = parse_utc_datetime(lease["last_success_at"])
                if last_ok and now - last_ok < timedelta(minutes=settings.JOB_DISCOVERY_INTERVAL_MINUTES):
                    return {"status": "skipped_interval_not_elapsed"}

        locked_until_str = (now + timedelta(minutes=5)).isoformat()
        conn.execute(
            """
            INSERT INTO scheduler_leases (job_name, locked_until, last_status)
            VALUES (?, ?, 'running')
            ON CONFLICT(job_name) DO UPDATE SET locked_until = excluded.locked_until, last_status = 'running'
            """,
            (lease_name, locked_until_str),
        )

    processed_users = 0
    try:
        with get_conn() as conn:
            profiles = conn.execute("SELECT * FROM profiles").fetchall()

        for row in profiles:
            prefs = loads_json(row["preferences"], {})
            titles = prefs.get("preferred_titles") or ["python"]
            query = titles[0] if titles else "python"
            candidate = {
                "id": row["id"],
                "full_name": row["full_name"],
                "email": row["email"],
                "skills": loads_json(row["skills"], []),
                "preferences": prefs,
            }
            discovery = discover_and_save_jobs(
                candidate=candidate,
                query=query,
                limit=5,
                use_live_source=True,
            )
            processed_users += 1
            notif_prefs = loads_json(row["notification_prefs"], {})
            if notif_prefs.get("on_discovery") and discovery["jobs"]:
                top = discovery["jobs"][0]
                email_service.send_notification(
                    user_id=row["id"],
                    to_email=row["email"],
                    event_key=f"discovery:{row['id']}:{top['id']}:{now.strftime('%Y%m%d')}",
                    event_type="job_discovered",
                    subject=f"JobMate AI: New match found — {top['title']}",
                    body=(
                        f"Hi {row['full_name']},\n\n"
                        f"JobMate AI discovered '{top['title']}' at {top['company']} "
                        f"(Relevance: {top['relevance']['relevance_score']}/100).\n"
                        f"Next action: Review the role and run a match check in your dashboard."
                    ),
                )

        with get_conn() as conn:
            conn.execute(
                """
                UPDATE scheduler_leases
                SET locked_until = NULL, last_success_at = ?, last_status = 'success'
                WHERE job_name = ?
                """,
                (utc_now_iso(), lease_name),
            )
        return {"status": "success", "processed_users": processed_users}
    except Exception as exc:
        logger.exception("Scheduled discovery failed: %s", exc)
        with get_conn() as conn:
            conn.execute(
                "UPDATE scheduler_leases SET locked_until = NULL, last_status = 'failed' WHERE job_name = ?",
                (lease_name,),
            )
        return {"status": "failed", "error": str(exc)}


if __name__ == "__main__":
    from backend.database.db import init_db

    init_db()
    print(run_scheduled_discovery())
