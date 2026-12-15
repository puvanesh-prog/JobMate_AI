"""
Public Demo API (PRD Section 6).

Allows visitors, recruiters, or learners to experience JobMate AI without signing up:
- Uses fictional sample data (Alex Developer + sample jobs).
- Isolates each visitor with a random cryptographically-unguessable `session_id`.
- Enforces TTL expiry, per-session AI request caps (`DEMO_MAX_REQUESTS`), and IP rate limits.
- Never submits real applications or touches authenticated user data.
"""

from datetime import datetime, timedelta, timezone
import secrets
import uuid

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.agents.application_agent import generate_application_draft
from backend.agents.interview_planner import build_interview_plan
from backend.agents.matching_agent import analyze_match
from backend.agents.report_agent import generate_interview_report
from backend.api.deps import enforce_ai_rate_limit
from backend.core.config import get_settings
from backend.database.db import dumps_json, get_conn, loads_json, parse_utc_datetime, to_iso_str, utc_now_iso
from backend.schemas.models import (
    DemoDraftRequest,
    DemoInterviewAnswerRequest,
    DemoInterviewStartRequest,
    DemoMatchRequest,
    DemoSessionCreateRequest,
)
from backend.services.job_sources.sample_jobs import SAMPLE_CANDIDATE, SAMPLE_JOBS
from workflows.interview_workflow import interview_turn_workflow

router = APIRouter(tags=["Public Demo"])


def _get_valid_demo_session(session_id: str, consume_ai_quota: bool = False) -> tuple[dict, dict]:
    settings = get_settings()
    if not settings.DEMO_ENABLED:
        raise HTTPException(status_code=503, detail="Public demo is currently disabled.")

    now = datetime.now(timezone.utc)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM demo_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Demo session not found.")

        expires_at = parse_utc_datetime(row["expires_at"])
        if expires_at is None or expires_at < now:
            conn.execute("DELETE FROM demo_sessions WHERE id = ?", (session_id,))
            raise HTTPException(
                status_code=410,
                detail="Demo session has expired. Start a fresh demo session to continue.",
            )

        req_count = row["request_count"]
        if consume_ai_quota:
            if req_count >= settings.DEMO_MAX_REQUESTS:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Demo request limit ({settings.DEMO_MAX_REQUESTS}) reached for this session. "
                        "Create a free account or start a new demo session."
                    ),
                )
            req_count += 1
            conn.execute(
                "UPDATE demo_sessions SET request_count = ? WHERE id = ?",
                (req_count, session_id),
            )

        state = loads_json(row["state"], {})
        session_meta = {
            "session_id": row["id"],
            "has_email": bool(row["email"]),
            "email_consent": bool(row["email_consent"]),
            "request_count": req_count,
            "max_requests": settings.DEMO_MAX_REQUESTS,
            "expires_at": to_iso_str(row["expires_at"]),
        }
        return session_meta, state


def _save_demo_state(session_id: str, state: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE demo_sessions SET state = ? WHERE id = ?",
            (dumps_json(state), session_id),
        )


def _find_sample_job(job_id: str) -> dict:
    for j in SAMPLE_JOBS:
        if j["id"] == job_id:
            return j
    raise HTTPException(status_code=404, detail="Sample job not found.")


@router.post("/api/demo/session", status_code=status.HTTP_201_CREATED)
def create_demo_session(payload: DemoSessionCreateRequest, request: Request):
    settings = get_settings()
    if not settings.DEMO_ENABLED:
        raise HTTPException(status_code=503, detail="Public demo is currently disabled.")
    enforce_ai_rate_limit(request, "demo_create", max_requests=20, window_seconds=60)

    if payload.email and not payload.email_consent:
        raise HTTPException(
            status_code=400,
            detail="Explicit consent is required if providing an optional email address.",
        )

    session_id = f"demo_{secrets.token_urlsafe(18)}"
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(minutes=settings.DEMO_SESSION_TTL_MINUTES)).isoformat()
    initial_state = {"matches": {}, "drafts": {}, "interviews": {}}

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO demo_sessions (id, email, email_consent, state, request_count, expires_at, created_at)
            VALUES (?, ?, ?, ?, 0, ?, ?)
            """,
            (
                session_id,
                str(payload.email) if payload.email and payload.email_consent else None,
                bool(payload.email_consent),
                dumps_json(initial_state),
                expires_at,
                now.isoformat(),
            ),
        )

    return {
        "session_id": session_id,
        "expires_at": expires_at,
        "max_requests": settings.DEMO_MAX_REQUESTS,
        "candidate": SAMPLE_CANDIDATE,
        "sample_jobs": SAMPLE_JOBS,
        "notice": "Public demo uses fictional sample data. Sessions expire automatically and cannot submit real applications.",
    }


@router.get("/api/demo/session/{session_id}")
def get_demo_session(session_id: str):
    meta, state = _get_valid_demo_session(session_id, consume_ai_quota=False)
    return {
        **meta,
        "candidate": SAMPLE_CANDIDATE,
        "sample_jobs": SAMPLE_JOBS,
        "state": state,
    }


@router.post("/api/demo/match")
def demo_match(payload: DemoMatchRequest, request: Request):
    enforce_ai_rate_limit(request, "demo_ai", max_requests=25, window_seconds=60)
    meta, state = _get_valid_demo_session(payload.session_id, consume_ai_quota=True)
    job = _find_sample_job(payload.sample_job_id)

    analysis = analyze_match(
        candidate=SAMPLE_CANDIDATE,
        job=job,
        resume_text=SAMPLE_CANDIDATE["summary"],
        actor_type="demo",
        actor_id=payload.session_id,
    )
    result = {
        "sample_job_id": job["id"],
        "job_title": job["title"],
        "company": job["company"],
        **analysis.model_dump(),
        "remaining_requests": meta["max_requests"] - meta["request_count"],
    }
    state.setdefault("matches", {})[job["id"]] = result
    _save_demo_state(payload.session_id, state)
    return result


@router.post("/api/demo/application-draft")
def demo_application_draft(payload: DemoDraftRequest, request: Request):
    enforce_ai_rate_limit(request, "demo_ai", max_requests=25, window_seconds=60)
    meta, state = _get_valid_demo_session(payload.session_id, consume_ai_quota=True)
    job = _find_sample_job(payload.sample_job_id)

    draft = generate_application_draft(
        candidate=SAMPLE_CANDIDATE,
        job=job,
        custom_questions=[
            "Why are you interested in this Generative AI role?",
            "Walk through one project that demonstrates your Python & LLM skills.",
        ],
        actor_type="demo",
        actor_id=payload.session_id,
    )
    result = {
        "sample_job_id": job["id"],
        "job_title": job["title"],
        "company": job["company"],
        "can_submit_real_application": False,
        **draft.model_dump(),
        "remaining_requests": meta["max_requests"] - meta["request_count"],
    }
    state.setdefault("drafts", {})[job["id"]] = result
    _save_demo_state(payload.session_id, state)
    return result


@router.post("/api/demo/interviews", status_code=status.HTTP_201_CREATED)
def demo_start_interview(payload: DemoInterviewStartRequest, request: Request):
    enforce_ai_rate_limit(request, "demo_ai", max_requests=25, window_seconds=60)
    meta, state = _get_valid_demo_session(payload.session_id, consume_ai_quota=True)

    plan = build_interview_plan(
        target_role=payload.target_role,
        experience_level="entry",
        interview_type="mixed",
        difficulty="medium",
        question_count=payload.question_count,
        focus_topics=["Generative AI", "Python", "RAG"],
        candidate=SAMPLE_CANDIDATE,
        actor_type="demo",
        actor_id=payload.session_id,
    )

    interview_id = f"demo_iv_{uuid.uuid4().hex[:12]}"
    questions = [
        {
            "id": f"q_{idx + 1}",
            "sequence_number": idx + 1,
            "topic": item["topic"],
            "question_text": item["question_text"],
            "answer": None,
        }
        for idx, item in enumerate(plan)
    ]

    interview_obj = {
        "id": interview_id,
        "target_role": payload.target_role,
        "status": "in_progress",
        "questions": questions,
        "report": None,
        "started_at": utc_now_iso(),
    }
    state.setdefault("interviews", {})[interview_id] = interview_obj
    _save_demo_state(payload.session_id, state)

    return {
        "interview_id": interview_id,
        "target_role": payload.target_role,
        "question_count": len(questions),
        "current_question": questions[0],
        "remaining_requests": meta["max_requests"] - meta["request_count"],
    }


@router.post("/api/demo/interviews/{interview_id}/answer")
def demo_submit_answer(
    interview_id: str,
    payload: DemoInterviewAnswerRequest,
    request: Request,
):
    enforce_ai_rate_limit(request, "demo_ai", max_requests=25, window_seconds=60)
    meta, state = _get_valid_demo_session(payload.session_id, consume_ai_quota=True)

    interview = state.get("interviews", {}).get(interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Demo interview not found in this session.")

    target_q = None
    for q in interview["questions"]:
        if payload.question_id and q["id"] == payload.question_id:
            target_q = q
            break
        if not payload.question_id and q["answer"] is None:
            target_q = q
            break

    if not target_q:
        raise HTTPException(status_code=400, detail="No pending question left in this demo interview.")
    if target_q["answer"] is not None:
        raise HTTPException(status_code=400, detail="Question already answered.")

    wf = interview_turn_workflow.invoke(
        {
            "target_role": interview["target_role"],
            "difficulty": "medium",
            "question_text": target_q["question_text"],
            "topic": target_q["topic"],
            "answer_text": payload.answer_text.strip(),
            "is_followup": True,  # Keep public demo strictly within 3-5 questions
            "remaining_planned": 0,
            "allow_followup": False,
            "actor_type": "demo",
            "actor_id": payload.session_id,
        }
    )
    feedback = wf["feedback"]
    target_q["answer"] = {
        "answer_text": payload.answer_text.strip(),
        "feedback": feedback,
    }

    next_q = next((q for q in interview["questions"] if q["answer"] is None), None)
    if next_q is None:
        interview["status"] = "completed"
        qa_records = [
            {
                "question": q["question_text"],
                "topic": q["topic"],
                "answer": q["answer"]["answer_text"],
                "scores": q["answer"]["feedback"]["scores"],
                "average_score": q["answer"]["feedback"]["average_score"],
            }
            for q in interview["questions"]
            if q["answer"] is not None
        ]
        report = generate_interview_report(
            target_role=interview["target_role"],
            qa_records=qa_records,
            actor_type="demo",
            actor_id=payload.session_id,
        )
        interview["report"] = report.model_dump()

    _save_demo_state(payload.session_id, state)

    return {
        "question_id": target_q["id"],
        "feedback": feedback,
        "next_question": next_q,
        "completed": next_q is None,
        "report": interview.get("report"),
        "remaining_requests": meta["max_requests"] - meta["request_count"],
    }


@router.get("/api/demo/interviews/{interview_id}/report")
def demo_get_report(interview_id: str, session_id: str = Query(...)):
    _, state = _get_valid_demo_session(session_id, consume_ai_quota=False)
    interview = state.get("interviews", {}).get(interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Demo interview not found in this session.")
    if not interview.get("report"):
        raise HTTPException(status_code=404, detail="Complete all demo questions first to generate the report.")
    return interview["report"]


@router.delete("/api/demo/session")
def delete_demo_session(session_id: str = Query(...)):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM demo_sessions WHERE id = ?", (session_id,))
    return {"deleted": cur.rowcount > 0, "session_id": session_id}
