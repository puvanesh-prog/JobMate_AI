"""Application Assistant & Tracker API with mandatory human approval gate."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.agents.application_agent import generate_application_draft
from backend.api.deps import enforce_ai_rate_limit, get_current_user, load_candidate_profile
from backend.core.config import get_settings
from backend.database.db import dumps_json, get_conn, loads_json, to_iso_str, utc_now_iso
from backend.schemas.models import (
    APPLICATION_STATUSES,
    ApplicationDraftRequest,
    ApplicationUpdateRequest,
    RecordSubmissionRequest,
)
from backend.services.email_service import email_service

router = APIRouter(tags=["Applications"])


def _row_to_app(row) -> dict:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "job_id": row["job_id"],
        "job_title": row["job_title"] if "job_title" in row.keys() else "",
        "company": row["company"] if "company" in row.keys() else "",
        "job_url": row["job_url"] if "job_url" in row.keys() else "",
        "status": row["status"],
        "cover_letter": row["cover_letter"],
        "short_message": row["short_message"],
        "answers": loads_json(row["answers"], []),
        "project_highlights": loads_json(row["project_highlights"], []),
        "tailoring_tips": loads_json(row["tailoring_tips"], []),
        "approved_at": to_iso_str(row["approved_at"]),
        "submitted_at": to_iso_str(row["submitted_at"]),
        "external_reference": row["external_reference"],
        "created_at": to_iso_str(row["created_at"]),
        "updated_at": to_iso_str(row["updated_at"]),
    }


def _log_event(conn, application_id: str, user_id: str, event_type: str, details: dict) -> None:
    conn.execute(
        """
        INSERT INTO application_events (id, application_id, user_id, event_type, details, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (str(uuid.uuid4()), application_id, user_id, event_type, dumps_json(details), utc_now_iso()),
    )


@router.post("/api/applications/draft", status_code=status.HTTP_201_CREATED)
def create_application_draft(
    payload: ApplicationDraftRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    enforce_ai_rate_limit(request, f"draft:{current_user['id']}", max_requests=25, window_seconds=60)
    user_id = current_user["id"]
    with get_conn() as conn:
        job_row = conn.execute("SELECT * FROM jobs WHERE id = ?", (payload.job_id,)).fetchone()
    if not job_row:
        raise HTTPException(status_code=404, detail="Job not found.")

    job = {
        "id": job_row["id"],
        "title": job_row["title"],
        "company": job_row["company"],
        "description": job_row["description"],
        "job_url": job_row["job_url"],
        "requirements": loads_json(job_row["requirements"], {}),
    }
    candidate = load_candidate_profile(user_id)
    draft = generate_application_draft(
        candidate=candidate,
        job=job,
        custom_questions=payload.custom_questions,
        actor_type="user",
        actor_id=user_id,
    )

    app_id = str(uuid.uuid4())
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO applications (
                id, user_id, job_id, status, cover_letter, short_message,
                answers, project_highlights, tailoring_tips, created_at, updated_at
            ) VALUES (?, ?, ?, 'Drafting', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                app_id,
                user_id,
                payload.job_id,
                draft.cover_letter,
                draft.short_message,
                dumps_json(draft.answers),
                dumps_json(draft.project_highlights),
                dumps_json(draft.tailoring_tips),
                now,
                now,
            ),
        )
        _log_event(conn, app_id, user_id, "draft_generated", {"ai_mode": draft.ai_mode})
        row = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a JOIN jobs j ON j.id = a.job_id
            WHERE a.id = ?
            """,
            (app_id,),
        ).fetchone()

    if candidate.get("notification_prefs", {}).get("on_draft_ready", True):
        email_service.send_notification(
            user_id=user_id,
            to_email=candidate["email"],
            event_key=f"draft_ready:{app_id}",
            event_type="draft_ready",
            subject=f"JobMate AI: Application draft ready — {job['title']} at {job['company']}",
            body=(
                f"Hi {candidate['full_name']},\n\n"
                f"Your tailored application draft for {job['title']} at {job['company']} is ready.\n"
                f"Next action: Review, edit, and explicitly approve the draft before opening the official link."
            ),
        )

    result = _row_to_app(row)
    result["draft_label"] = draft.draft_label
    result["ai_mode"] = draft.ai_mode
    return result


@router.get("/api/applications")
def list_applications(current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            WHERE a.user_id = ?
            ORDER BY a.updated_at DESC
            """,
            (current_user["id"],),
        ).fetchall()
    return [_row_to_app(r) for r in rows]


@router.get("/api/applications/{application_id}")
def get_application(application_id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            WHERE a.id = ? AND a.user_id = ?
            """,
            (application_id, user_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Application not found.")
        events = conn.execute(
            "SELECT * FROM application_events WHERE application_id = ? AND user_id = ? ORDER BY created_at ASC",
            (application_id, user_id),
        ).fetchall()

    res = _row_to_app(row)
    res["events"] = [
        {
            "id": e["id"],
            "event_type": e["event_type"],
            "details": loads_json(e["details"], {}),
            "created_at": to_iso_str(e["created_at"]),
        }
        for e in events
    ]
    return res


@router.patch("/api/applications/{application_id}")
def update_application(
    application_id: str,
    payload: ApplicationUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]
    if payload.status is not None and payload.status not in APPLICATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{payload.status}'. Allowed: {', '.join(APPLICATION_STATUSES)}",
        )

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM applications WHERE id = ? AND user_id = ?",
            (application_id, user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Application not found.")

        if payload.status == "Applied" and not existing["approved_at"]:
            raise HTTPException(
                status_code=400,
                detail="Explicit user approval (/approve) is required before marking an application as Applied.",
            )

        updates = payload.model_dump(exclude_unset=True)
        set_clauses = ["updated_at = ?"]
        values: list = [utc_now_iso()]

        for col, val in updates.items():
            set_clauses.append(f"{col} = ?")
            values.append(dumps_json(val) if col == "answers" else val)

        values.extend([application_id, user_id])
        conn.execute(
            f"UPDATE applications SET {', '.join(set_clauses)} WHERE id = ? AND user_id = ?",
            tuple(values),
        )
        if payload.status:
            _log_event(conn, application_id, user_id, "status_changed", {"status": payload.status})

        row = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a JOIN jobs j ON j.id = a.job_id
            WHERE a.id = ? AND a.user_id = ?
            """,
            (application_id, user_id),
        ).fetchone()
    return _row_to_app(row)


@router.post("/api/applications/{application_id}/approve")
def approve_application(application_id: str, current_user: dict = Depends(get_current_user)):
    """Explicit user approval step before any submission can be recorded."""
    user_id = current_user["id"]
    now = utc_now_iso()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM applications WHERE id = ? AND user_id = ?",
            (application_id, user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Application not found.")

        conn.execute(
            """
            UPDATE applications
            SET approved_at = ?, status = 'Ready for review', updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (now, now, application_id, user_id),
        )
        _log_event(conn, application_id, user_id, "user_approved", {"approved_at": now})
        row = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a JOIN jobs j ON j.id = a.job_id
            WHERE a.id = ? AND a.user_id = ?
            """,
            (application_id, user_id),
        ).fetchone()
    return _row_to_app(row)


@router.post("/api/applications/{application_id}/record-submission")
def record_submission(
    application_id: str,
    payload: RecordSubmissionRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Record a user-confirmed application submission after opening the official link.
    Enforces: (1) confirmed_accurate, (2) prior approved_at, (3) rolling 24h daily limit.
    """
    if not payload.confirmed_accurate:
        raise HTTPException(status_code=400, detail="Please confirm the application details are accurate.")

    user_id = current_user["id"]
    settings = get_settings()
    since_24h = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    now = utc_now_iso()

    with get_conn() as conn:
        existing = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a JOIN jobs j ON j.id = a.job_id
            WHERE a.id = ? AND a.user_id = ?
            """,
            (application_id, user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Application not found.")
        if not existing["approved_at"]:
            raise HTTPException(
                status_code=400,
                detail="Application must be explicitly approved (/approve) before recording submission.",
            )

        count_row = conn.execute(
            "SELECT COUNT(*) AS c FROM applications WHERE user_id = ? AND submitted_at >= ?",
            (user_id, since_24h),
        ).fetchone()
        if count_row["c"] >= settings.effective_daily_limit:
            raise HTTPException(
                status_code=429,
                detail=f"Daily submission limit ({settings.effective_daily_limit} per 24h) reached.",
            )

        conn.execute(
            """
            UPDATE applications
            SET status = 'Applied', submitted_at = ?, external_reference = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (now, payload.external_reference.strip(), now, application_id, user_id),
        )
        _log_event(
            conn,
            application_id,
            user_id,
            "submission_recorded",
            {"external_reference": payload.external_reference.strip()},
        )
        row = conn.execute(
            """
            SELECT a.*, j.title AS job_title, j.company AS company, j.job_url AS job_url
            FROM applications a JOIN jobs j ON j.id = a.job_id
            WHERE a.id = ? AND a.user_id = ?
            """,
            (application_id, user_id),
        ).fetchone()

    candidate = load_candidate_profile(user_id)
    if candidate.get("notification_prefs", {}).get("on_submission", True):
        email_service.send_notification(
            user_id=user_id,
            to_email=candidate["email"],
            event_key=f"submitted:{application_id}",
            event_type="application_submitted",
            subject=f"JobMate AI: Application recorded — {existing['job_title']} at {existing['company']}",
            body=(
                f"Hi {candidate['full_name']},\n\n"
                f"Your submission for {existing['job_title']} at {existing['company']} was recorded on {now[:10]}.\n"
                f"Next action: Practise a tailored mock interview for {existing['job_title']}."
            ),
        )

    return _row_to_app(row)
