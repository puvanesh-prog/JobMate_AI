"""Jobs discovery, manual job import, and resume-job matching API."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.agents.job_discovery_agent import compute_relevance_score, discover_and_save_jobs
from backend.agents.matching_agent import analyze_match
from backend.api.deps import enforce_ai_rate_limit, get_current_user, load_candidate_profile
from backend.database.db import dumps_json, get_conn, loads_json, to_iso_str, utc_now_iso
from backend.schemas.models import JobDiscoverRequest, ManualJobCreate, MatchCorrectionRequest
from backend.services.job_sources.remotive import _extract_skills
from backend.services.job_sources.sample_jobs import SAMPLE_JOBS

router = APIRouter(tags=["Jobs & Matching"])


def _row_to_job(row) -> dict:
    return {
        "id": row["id"],
        "source": row["source"],
        "external_id": row["external_id"],
        "title": row["title"],
        "company": row["company"],
        "location": row["location"],
        "work_mode": row["work_mode"],
        "description": row["description"],
        "job_url": row["job_url"],
        "requirements": loads_json(row["requirements"], {}),
        "discovered_at": to_iso_str(row["discovered_at"]),
        "last_verified_at": to_iso_str(row["last_verified_at"]),
    }


def _seed_sample_jobs_if_empty() -> None:
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()["c"]
        if count > 0:
            return
        now = utc_now_iso()
        for item in SAMPLE_JOBS:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, source, external_id, title, company, location,
                    work_mode, description, job_url, requirements,
                    discovered_at, last_verified_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    item["source"],
                    item["external_id"],
                    item["title"],
                    item["company"],
                    item["location"],
                    item["work_mode"],
                    item["description"],
                    item["job_url"],
                    dumps_json(item["requirements"]),
                    now,
                    now,
                ),
            )


@router.get("/api/jobs")
def list_jobs(current_user: dict = Depends(get_current_user)):
    _seed_sample_jobs_if_empty()
    candidate = load_candidate_profile(current_user["id"])
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY discovered_at DESC LIMIT 50").fetchall()
    jobs = []
    for r in rows:
        job = _row_to_job(r)
        job["relevance"] = compute_relevance_score(candidate, job)
        jobs.append(job)
    jobs.sort(key=lambda j: j["relevance"]["relevance_score"], reverse=True)
    return jobs


@router.post("/api/jobs/discover")
def discover_jobs(
    payload: JobDiscoverRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    enforce_ai_rate_limit(request, f"discover:{current_user['id']}", max_requests=15, window_seconds=60)
    candidate = load_candidate_profile(current_user["id"])
    return discover_and_save_jobs(
        candidate=candidate,
        query=payload.query,
        limit=payload.limit,
        use_live_source=payload.use_live_source,
    )


@router.post("/api/jobs/manual", status_code=status.HTTP_201_CREATED)
def add_manual_job(payload: ManualJobCreate, current_user: dict = Depends(get_current_user)):
    """Save a user-provided job URL or pasted job description."""
    skills = payload.required_skills or _extract_skills(f"{payload.title} {payload.description}")
    job_id = str(uuid.uuid4())
    now = utc_now_iso()
    requirements = {
        "required_skills": skills,
        "experience_level": payload.experience_level,
        "employment_type": "user_provided",
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO jobs (
                id, source, external_id, title, company, location,
                work_mode, description, job_url, requirements,
                discovered_at, last_verified_at
            ) VALUES (?, 'user_manual', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                job_id,
                payload.title.strip(),
                payload.company.strip(),
                payload.location.strip(),
                payload.work_mode,
                payload.description.strip(),
                payload.job_url.strip(),
                dumps_json(requirements),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return _row_to_job(row)


@router.get("/api/jobs/{job_id}")
def get_job(job_id: str, current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Job not found.")
    return _row_to_job(row)


@router.post("/api/jobs/{job_id}/match")
def match_job(
    job_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    enforce_ai_rate_limit(request, f"match:{current_user['id']}", max_requests=25, window_seconds=60)
    user_id = current_user["id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Job not found.")

    job = _row_to_job(row)
    candidate = load_candidate_profile(user_id)
    analysis = analyze_match(
        candidate=candidate,
        job=job,
        resume_text=candidate.get("latest_resume_text", ""),
        actor_type="user",
        actor_id=user_id,
    )

    match_id = str(uuid.uuid4())
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO job_matches (
                id, user_id, job_id, score, matching_skills, missing_skills,
                weak_skills, relevant_projects, improvements, recommendation,
                explanation, ai_mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match_id,
                user_id,
                job_id,
                analysis.score,
                dumps_json(analysis.matching_skills),
                dumps_json(analysis.missing_skills),
                dumps_json(analysis.weakly_evidenced_skills),
                dumps_json(analysis.relevant_projects),
                dumps_json(analysis.resume_improvements),
                analysis.recommendation,
                analysis.explanation,
                analysis.ai_mode,
                now,
            ),
        )

    return {
        "id": match_id,
        "job_id": job_id,
        "job_title": job["title"],
        "company": job["company"],
        **analysis.model_dump(),
        "created_at": now,
    }


@router.get("/api/matches")
def list_matches(current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT m.*, j.title AS job_title, j.company AS company
            FROM job_matches m
            JOIN jobs j ON j.id = m.job_id
            WHERE m.user_id = ?
            ORDER BY m.created_at DESC
            LIMIT 30
            """,
            (current_user["id"],),
        ).fetchall()

    return [
        {
            "id": r["id"],
            "job_id": r["job_id"],
            "job_title": r["job_title"],
            "company": r["company"],
            "score": r["score"],
            "matching_skills": loads_json(r["matching_skills"], []),
            "missing_skills": loads_json(r["missing_skills"], []),
            "weakly_evidenced_skills": loads_json(r["weak_skills"], []),
            "relevant_projects": loads_json(r["relevant_projects"], []),
            "resume_improvements": loads_json(r["improvements"], []),
            "recommendation": r["recommendation"],
            "explanation": r["explanation"],
            "ai_mode": r["ai_mode"],
            "created_at": to_iso_str(r["created_at"]),
        }
        for r in rows
    ]


@router.put("/api/matches/{match_id}")
def correct_match(
    match_id: str,
    payload: MatchCorrectionRequest,
    current_user: dict = Depends(get_current_user),
):
    """Allow the candidate to correct match analysis fields (PRD Section 9.3)."""
    user_id = current_user["id"]
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM job_matches WHERE id = ? AND user_id = ?",
            (match_id, user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Match record not found.")

        matching_skills = (
            payload.matching_skills
            if payload.matching_skills is not None
            else loads_json(existing["matching_skills"], [])
        )
        missing_skills = (
            payload.missing_skills
            if payload.missing_skills is not None
            else loads_json(existing["missing_skills"], [])
        )
        weak_skills = (
            payload.weakly_evidenced_skills
            if payload.weakly_evidenced_skills is not None
            else loads_json(existing["weak_skills"], [])
        )
        explanation = payload.explanation if payload.explanation is not None else existing["explanation"]
        recommendation = payload.recommendation if payload.recommendation is not None else existing["recommendation"]

        conn.execute(
            """
            UPDATE job_matches
            SET matching_skills = ?, missing_skills = ?, weak_skills = ?,
                explanation = ?, recommendation = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                dumps_json(matching_skills),
                dumps_json(missing_skills),
                dumps_json(weak_skills),
                explanation,
                recommendation,
                match_id,
                user_id,
            ),
        )
    return {"id": match_id, "updated": True}
