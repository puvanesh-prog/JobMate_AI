"""Health check and restricted Admin/Operations monitoring endpoints."""

from fastapi import APIRouter, Depends

from backend.api.deps import require_admin
from backend.core.config import get_settings
from backend.database.db import get_conn, to_iso_str
from backend.services.llm_service import llm_service

router = APIRouter(tags=["Operations"])


@router.get("/api/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "environment": settings.APP_ENV,
        "llm_provider": settings.LLM_PROVIDER,
        "live_llm_configured": llm_service.is_live_configured(),
        "database_backend": "postgresql" if settings.postgres_enabled else "sqlite",
        "supabase_configured": settings.supabase_enabled,
        "demo_enabled": settings.DEMO_ENABLED,
    }


@router.get("/api/admin/metrics")
def admin_metrics(_admin: dict = Depends(require_admin)):
    """
    Operational metrics without exposing private candidate resumes or answer text
    (PRD Section 3.3 & 20).
    """
    with get_conn() as conn:
        users_count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        demo_count = conn.execute("SELECT COUNT(*) AS c FROM demo_sessions").fetchone()["c"]
        jobs_count = conn.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()["c"]
        apps_count = conn.execute("SELECT COUNT(*) AS c FROM applications").fetchone()["c"]
        interviews_count = conn.execute("SELECT COUNT(*) AS c FROM interviews").fetchone()["c"]
        usage_rows = conn.execute(
            """
            SELECT operation, ai_mode, COUNT(*) AS calls,
                   SUM(tokens_estimated) AS total_tokens,
                   SUM(CASE WHEN success = FALSE THEN 1 ELSE 0 END) AS failures
            FROM usage_metrics
            GROUP BY operation, ai_mode
            """
        ).fetchall()
        leases = conn.execute("SELECT * FROM scheduler_leases").fetchall()

    lease_list = []
    for r in leases:
        item = dict(r)
        item["locked_until"] = to_iso_str(item.get("locked_until"))
        item["last_success_at"] = to_iso_str(item.get("last_success_at"))
        lease_list.append(item)

    return {
        "totals": {
            "users": users_count,
            "active_demo_sessions": demo_count,
            "jobs": jobs_count,
            "applications": apps_count,
            "interviews": interviews_count,
        },
        "ai_usage_summary": [dict(r) for r in usage_rows],
        "scheduler_leases": lease_list,
    }
