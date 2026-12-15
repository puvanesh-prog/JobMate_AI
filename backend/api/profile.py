"""Candidate Profile, Resume Upload/Parsing, Notifications, and Dashboard Analytics API."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from backend.api.deps import get_current_user, load_candidate_profile
from backend.core.config import get_settings
from backend.database.db import dumps_json, get_conn, loads_json, parse_utc_datetime, to_iso_str, utc_now_iso
from backend.schemas.models import ProfileUpdate
from backend.services.resume_parser import (
    extract_text_from_resume,
    parse_resume_text,
    save_private_resume_file,
    validate_resume_upload,
)

router = APIRouter(tags=["Profile & Resumes"])


@router.get("/api/profile")
def get_profile(current_user: dict = Depends(get_current_user)):
    profile = load_candidate_profile(current_user["id"])
    profile.pop("latest_resume_text", None)
    return profile


@router.put("/api/profile")
def update_profile(payload: ProfileUpdate, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return get_profile(current_user)

    json_cols = {
        "education",
        "skills",
        "projects",
        "certifications",
        "experience",
        "preferences",
        "confirmed_fields",
        "notification_prefs",
    }

    set_clauses = ["updated_at = ?"]
    values: list = [utc_now_iso()]

    for col, val in updates.items():
        set_clauses.append(f"{col} = ?")
        values.append(dumps_json(val) if col in json_cols else val)

    values.append(user_id)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE profiles SET {', '.join(set_clauses)} WHERE id = ?",
            tuple(values),
        )
        if "full_name" in updates and updates["full_name"]:
            conn.execute(
                "UPDATE users SET full_name = ? WHERE id = ?",
                (updates["full_name"], user_id),
            )

    return get_profile(current_user)


@router.post("/api/resumes", status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """
    Upload and parse a resume (PDF, DOCX, TXT).
    Does NOT silently overwrite user-confirmed profile fields; returns extracted
    suggestions (`parsed_data`) with `needs_confirmation` flags for review.
    """
    user_id = current_user["id"]
    content = await file.read()
    try:
        ext = validate_resume_upload(file.filename or "resume", content)
        extracted_text = extract_text_from_resume(ext, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_path = save_private_resume_file(user_id, file.filename or f"resume{ext}", content)
    parsed = parse_resume_text(extracted_text)
    resume_id = str(uuid.uuid4())
    now = utc_now_iso()

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO resumes (id, user_id, file_path, original_filename, parsed_text, parsed_data, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resume_id,
                user_id,
                file_path,
                file.filename or f"resume{ext}",
                extracted_text[:50000],
                dumps_json(parsed.model_dump()),
                now,
            ),
        )

    return {
        "id": resume_id,
        "original_filename": file.filename,
        "parsed_data": parsed.model_dump(),
        "text_preview": extracted_text[:600],
        "note": "Review the extracted details and save what you confirm to your profile.",
        "created_at": now,
    }


@router.get("/api/resumes")
def list_resumes(current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, original_filename, parsed_data, created_at
            FROM resumes WHERE user_id = ? ORDER BY created_at DESC
            """,
            (current_user["id"],),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "original_filename": r["original_filename"],
            "parsed_data": loads_json(r["parsed_data"], {}),
            "created_at": to_iso_str(r["created_at"]),
        }
        for r in rows
    ]


@router.delete("/api/resumes/{resume_id}")
def delete_resume(resume_id: str, current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, file_path FROM resumes WHERE id = ? AND user_id = ?",
            (resume_id, current_user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Resume not found.")
        conn.execute(
            "DELETE FROM resumes WHERE id = ? AND user_id = ?",
            (resume_id, current_user["id"]),
        )
    try:
        Path(row["file_path"]).unlink(missing_ok=True)
    except OSError:
        pass
    return {"deleted": True, "id": resume_id}


@router.get("/api/notifications")
def list_notifications(current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, event_type, channel, subject, body, status, sent_at, created_at
            FROM notification_logs
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 30
            """,
            (current_user["id"],),
        ).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["sent_at"] = to_iso_str(item.get("sent_at"))
        item["created_at"] = to_iso_str(item.get("created_at"))
        result.append(item)
    return result


@router.get("/api/dashboard/analytics")
def dashboard_analytics(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    profile = load_candidate_profile(user_id)
    settings = get_settings()

    checks = [
        bool(profile.get("full_name")),
        bool(profile.get("summary")),
        bool(profile.get("skills")),
        bool(profile.get("projects")),
        bool(profile.get("education")),
        bool(profile.get("latest_resume_text")),
    ]
    profile_completion = round((sum(checks) / len(checks)) * 100)

    since_24h = datetime.now(timezone.utc) - timedelta(hours=24)

    with get_conn() as conn:
        apps = conn.execute(
            "SELECT status, submitted_at FROM applications WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        interviews = conn.execute(
            """
            SELECT id, target_role, overall_score, status, completed_at
            FROM interviews WHERE user_id = ? ORDER BY started_at DESC
            """,
            (user_id,),
        ).fetchall()
        jobs_count = conn.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()["c"]
        matches_count = conn.execute(
            "SELECT COUNT(*) AS c FROM job_matches WHERE user_id = ?",
            (user_id,),
        ).fetchone()["c"]

    by_status: dict[str, int] = {}
    submitted_last_24h = 0
    for a in apps:
        by_status[a["status"]] = by_status.get(a["status"], 0) + 1
        submitted_dt = parse_utc_datetime(a["submitted_at"])
        if submitted_dt and submitted_dt >= since_24h:
            submitted_last_24h += 1

    completed_scores = [i["overall_score"] for i in interviews if i["overall_score"] is not None]
    recent_score = completed_scores[0] if completed_scores else None

    if profile_completion < 60:
        next_action = "Upload your resume or add your skills and projects in My Profile."
    elif matches_count == 0:
        next_action = "Discover roles in Find Jobs and run a Resume-Job Match."
    elif not completed_scores:
        next_action = "Start a role-specific Mock Interview to establish your baseline score."
    else:
        next_action = "Review your latest interview report and refine weak topic areas."

    return {
        "profile_completion_pct": profile_completion,
        "jobs_available": jobs_count,
        "matches_completed": matches_count,
        "applications_by_status": by_status,
        "total_applications": len(apps),
        "daily_submissions_used": submitted_last_24h,
        "daily_submission_limit": settings.effective_daily_limit,
        "interviews_total": len(interviews),
        "recent_interview_score": recent_score,
        "score_trend": list(reversed(completed_scores[:6])),
        "suggested_next_action": next_action,
    }
