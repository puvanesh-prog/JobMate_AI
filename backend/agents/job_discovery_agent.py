"""
Job Discovery & Normalisation Agent (PRD Section 8 & 13).

Retrieves jobs from permitted sources (Remotive public API or curated sample catalog),
normalises fields, deduplicates by (source, external_id) and URL, computes an
explainable relevance score against candidate preferences, and persists to `jobs`.
"""

import logging
import uuid

from backend.database.db import dumps_json, get_conn, loads_json, to_iso_str, utc_now_iso
from backend.services.job_sources.remotive import fetch_remotive_jobs
from backend.services.job_sources.sample_jobs import SAMPLE_JOBS

logger = logging.getLogger(__name__)


def compute_relevance_score(candidate: dict, job: dict) -> dict:
    """Explainable heuristic relevance score combining skills, title, and work mode."""
    cand_skills = {s.lower() for s in candidate.get("skills", [])}
    req_skills = [s for s in job.get("requirements", {}).get("required_skills", [])]
    req_lower = {s.lower() for s in req_skills}

    overlap = sorted(cand_skills & req_lower)
    skill_ratio = (len(overlap) / len(req_lower)) if req_lower else 0.5
    skill_pts = round(skill_ratio * 60)

    prefs = candidate.get("preferences") or {}
    pref_titles = [t.lower() for t in prefs.get("preferred_titles", [])]
    title_lower = (job.get("title") or "").lower()
    title_match = any(
        word in title_lower
        for t in pref_titles
        for word in t.split()
        if len(word) > 2
    )
    title_pts = 20 if title_match else 8

    pref_mode = (prefs.get("work_mode") or "any").lower()
    job_mode = (job.get("work_mode") or "remote").lower()
    mode_pts = 20 if pref_mode in ("any", job_mode) else 5

    total = min(100, skill_pts + title_pts + mode_pts)
    return {
        "relevance_score": total,
        "factors": {
            "skill_overlap_points": skill_pts,
            "title_alignment_points": title_pts,
            "work_mode_points": mode_pts,
            "matched_skills_count": len(overlap),
        },
        "note": "Relevance score prioritises matching skills and stated preferences; it is not a hiring guarantee.",
    }


def discover_and_save_jobs(
    *,
    candidate: dict,
    query: str = "python",
    limit: int = 8,
    use_live_source: bool = True,
) -> dict:
    """Discover, deduplicate, score, and persist jobs from permitted sources."""
    raw_jobs: list[dict] = []
    source_used = "sample_catalog"

    if use_live_source:
        try:
            raw_jobs = fetch_remotive_jobs(query=query, limit=limit)
            if raw_jobs:
                source_used = "remotive_api"
        except Exception as exc:
            logger.warning("Live job source unavailable (%s); falling back to sample catalog.", exc)

    if not raw_jobs:
        raw_jobs = [dict(j) for j in SAMPLE_JOBS][:limit]
        source_used = "sample_catalog"

    now = utc_now_iso()
    saved_jobs: list[dict] = []
    duplicates_skipped = 0

    with get_conn() as conn:
        for item in raw_jobs:
            source = item["source"]
            external_id = item["external_id"]
            job_url = (item.get("job_url") or "").strip()

            existing = conn.execute(
                """
                SELECT id FROM jobs
                WHERE (source = ? AND external_id = ?)
                   OR (job_url != '' AND job_url = ?)
                """,
                (source, external_id, job_url),
            ).fetchone()

            if existing:
                conn.execute(
                    "UPDATE jobs SET last_verified_at = ? WHERE id = ?",
                    (now, existing["id"]),
                )
                duplicates_skipped += 1
                row = conn.execute("SELECT * FROM jobs WHERE id = ?", (existing["id"],)).fetchone()
            else:
                job_id = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO jobs (
                        id, source, external_id, title, company, location,
                        work_mode, description, job_url, requirements,
                        discovered_at, last_verified_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job_id,
                        source,
                        external_id,
                        item["title"],
                        item["company"],
                        item.get("location", "Remote"),
                        item.get("work_mode", "remote"),
                        item["description"],
                        job_url,
                        dumps_json(item.get("requirements", {})),
                        now,
                        now,
                    ),
                )
                row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()

            job_dict = {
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
            job_dict["relevance"] = compute_relevance_score(candidate, job_dict)
            saved_jobs.append(job_dict)

    saved_jobs.sort(key=lambda j: j["relevance"]["relevance_score"], reverse=True)
    return {
        "source_used": source_used,
        "discovered_count": len(saved_jobs),
        "duplicates_updated": duplicates_skipped,
        "jobs": saved_jobs,
    }
