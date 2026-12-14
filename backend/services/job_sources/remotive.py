"""
Permitted public job feed adapter: Remotive Public API.

Remotive exposes a documented, open JSON API (`https://remotive.com/api/remote-jobs`)
without bypassing authentication, CAPTCHAs, or platform restrictions.
"""

from html import unescape
import logging
import re

import httpx

from backend.services.resume_parser import KNOWN_SKILLS

logger = logging.getLogger(__name__)

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"


def _strip_html(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    text = unescape(text)
    return " ".join(text.split())


def _extract_skills(text: str) -> list[str]:
    lowered = text.lower()
    return [
        skill
        for skill in KNOWN_SKILLS
        if re.search(rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])", lowered)
    ]


def fetch_remotive_jobs(query: str = "python", limit: int = 8) -> list[dict]:
    """Fetch and normalize jobs from the Remotive public API."""
    params = {"search": query, "limit": limit}
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(REMOTIVE_API_URL, params=params)
        resp.raise_for_status()
        payload = resp.json()

    jobs = []
    for item in (payload.get("jobs") or [])[:limit]:
        clean_desc = _strip_html(item.get("description", ""))[:5000]
        skills = _extract_skills(f"{item.get('title', '')} {clean_desc}")
        jobs.append(
            {
                "source": "remotive_api",
                "external_id": str(item.get("id", "")),
                "title": (item.get("title") or "Untitled Role")[:160],
                "company": (item.get("company_name") or "Unknown Company")[:120],
                "location": (item.get("candidate_required_location") or "Remote")[:120],
                "work_mode": "remote",
                "description": clean_desc,
                "job_url": item.get("url") or "",
                "requirements": {
                    "required_skills": skills,
                    "experience_level": "entry",
                    "employment_type": item.get("job_type") or "full_time",
                    "salary": item.get("salary") or "",
                },
            }
        )
    return jobs
