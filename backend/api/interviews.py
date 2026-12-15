"""AI Interviewer API: start sessions, submit answers, adaptive follow-ups, and final report."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.agents.interview_planner import build_interview_plan
from backend.agents.report_agent import generate_interview_report
from backend.api.deps import enforce_ai_rate_limit, get_current_user, load_candidate_profile
from backend.database.db import dumps_json, get_conn, loads_json, to_iso_str, utc_now_iso
from backend.schemas.models import InterviewAnswerRequest, InterviewCreateRequest
from workflows.interview_workflow import interview_turn_workflow

router = APIRouter(tags=["AI Interviewer"])


def _load_interview_owned(interview_id: str, user_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM interviews WHERE id = ? AND user_id = ?",
            (interview_id, user_id),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    return row


def _insert_question(conn, interview_id: str, question_text: str, topic: str, seq: int, is_followup: bool = False) -> dict:
    qid = str(uuid.uuid4())
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO interview_questions (id, interview_id, question_text, topic, sequence_number, is_followup, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (qid, interview_id, question_text, topic, seq, bool(is_followup), now),
    )
    return {
        "id": qid,
        "interview_id": interview_id,
        "question_text": question_text,
        "topic": topic,
        "sequence_number": seq,
        "is_followup": is_followup,
        "created_at": now,
    }


@router.post("/api/interviews", status_code=status.HTTP_201_CREATED)
def start_interview(
    payload: InterviewCreateRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    enforce_ai_rate_limit(request, f"interview_start:{current_user['id']}", max_requests=15, window_seconds=60)
    user_id = current_user["id"]
    candidate = load_candidate_profile(user_id)

    plan = build_interview_plan(
        target_role=payload.target_role,
        experience_level=payload.experience_level,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        focus_topics=payload.focus_topics,
        candidate=candidate,
        actor_type="user",
        actor_id=user_id,
    )

    interview_id = str(uuid.uuid4())
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO interviews (
                id, user_id, target_role, experience_level, interview_type,
                difficulty, question_count, focus_topics, plan, status, started_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'in_progress', ?)
            """,
            (
                interview_id,
                user_id,
                payload.target_role.strip(),
                payload.experience_level,
                payload.interview_type,
                payload.difficulty,
                len(plan),
                dumps_json(payload.focus_topics),
                dumps_json(plan),
                now,
            ),
        )
        first_q = _insert_question(
            conn,
            interview_id,
            plan[0]["question_text"],
            plan[0]["topic"],
            1,
            is_followup=False,
        )

    return {
        "id": interview_id,
        "target_role": payload.target_role.strip(),
        "interview_type": payload.interview_type,
        "difficulty": payload.difficulty,
        "question_count": len(plan),
        "status": "in_progress",
        "current_question": first_q,
        "started_at": now,
    }


@router.get("/api/interviews")
def list_interviews(current_user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, target_role, experience_level, interview_type, difficulty,
                   question_count, status, overall_score, started_at, completed_at
            FROM interviews
            WHERE user_id = ?
            ORDER BY started_at DESC
            """,
            (current_user["id"],),
        ).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["started_at"] = to_iso_str(item.get("started_at"))
        item["completed_at"] = to_iso_str(item.get("completed_at"))
        result.append(item)
    return result


@router.get("/api/interviews/{interview_id}")
def get_interview(interview_id: str, current_user: dict = Depends(get_current_user)):
    row = _load_interview_owned(interview_id, current_user["id"])
    with get_conn() as conn:
        questions = conn.execute(
            "SELECT * FROM interview_questions WHERE interview_id = ? ORDER BY sequence_number ASC",
            (interview_id,),
        ).fetchall()
        answers = conn.execute(
            "SELECT * FROM interview_answers WHERE interview_id = ? ORDER BY created_at ASC",
            (interview_id,),
        ).fetchall()

    ans_by_q = {a["question_id"]: a for a in answers}
    qa_list = []
    pending_question = None
    for q in questions:
        a = ans_by_q.get(q["id"])
        q_dict = {
            "id": q["id"],
            "question_text": q["question_text"],
            "topic": q["topic"],
            "sequence_number": q["sequence_number"],
            "is_followup": bool(q["is_followup"]),
            "answer": (
                {
                    "answer_text": a["answer_text"],
                    "scores": loads_json(a["scores"], {}),
                    "feedback": loads_json(a["feedback"], {}),
                }
                if a
                else None
            ),
        }
        qa_list.append(q_dict)
        if not a and pending_question is None:
            pending_question = q_dict

    return {
        "id": row["id"],
        "target_role": row["target_role"],
        "experience_level": row["experience_level"],
        "interview_type": row["interview_type"],
        "difficulty": row["difficulty"],
        "question_count": row["question_count"],
        "status": row["status"],
        "overall_score": row["overall_score"],
        "report": loads_json(row["report"], None),
        "current_question": pending_question,
        "questions": qa_list,
        "started_at": to_iso_str(row["started_at"]),
        "completed_at": to_iso_str(row["completed_at"]),
    }


@router.post("/api/interviews/{interview_id}/answer")
def submit_answer(
    interview_id: str,
    payload: InterviewAnswerRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    enforce_ai_rate_limit(request, f"interview_ans:{current_user['id']}", max_requests=30, window_seconds=60)
    user_id = current_user["id"]
    interview = _load_interview_owned(interview_id, user_id)
    if interview["status"] == "completed":
        raise HTTPException(status_code=400, detail="This interview is already completed.")

    plan = loads_json(interview["plan"], [])

    with get_conn() as conn:
        if payload.question_id:
            q_row = conn.execute(
                "SELECT * FROM interview_questions WHERE id = ? AND interview_id = ?",
                (payload.question_id, interview_id),
            ).fetchone()
        else:
            q_row = conn.execute(
                """
                SELECT q.* FROM interview_questions q
                LEFT JOIN interview_answers a ON a.question_id = q.id
                WHERE q.interview_id = ? AND a.id IS NULL
                ORDER BY q.sequence_number ASC LIMIT 1
                """,
                (interview_id,),
            ).fetchone()

        if not q_row:
            raise HTTPException(status_code=400, detail="No unanswered question found. Call /complete to finish.")

        already = conn.execute(
            "SELECT id FROM interview_answers WHERE question_id = ?",
            (q_row["id"],),
        ).fetchone()
        if already:
            raise HTTPException(status_code=400, detail="This question has already been answered.")

        asked_main_count = conn.execute(
            "SELECT COUNT(*) AS c FROM interview_questions WHERE interview_id = ? AND is_followup = FALSE",
            (interview_id,),
        ).fetchone()["c"]
        total_asked = conn.execute(
            "SELECT COUNT(*) AS c FROM interview_questions WHERE interview_id = ?",
            (interview_id,),
        ).fetchone()["c"]

    remaining_planned = max(0, len(plan) - asked_main_count)
    wf_result = interview_turn_workflow.invoke(
        {
            "target_role": interview["target_role"],
            "difficulty": interview["difficulty"],
            "question_text": q_row["question_text"],
            "topic": q_row["topic"],
            "answer_text": payload.answer_text.strip(),
            "is_followup": bool(q_row["is_followup"]),
            "remaining_planned": remaining_planned,
            "allow_followup": True,
            "actor_type": "user",
            "actor_id": user_id,
        }
    )

    feedback = wf_result["feedback"]
    followup = wf_result.get("followup")
    next_question = None

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO interview_answers (id, question_id, interview_id, user_id, answer_text, scores, feedback, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                q_row["id"],
                interview_id,
                user_id,
                payload.answer_text.strip(),
                dumps_json(feedback["scores"]),
                dumps_json(feedback),
                utc_now_iso(),
            ),
        )

        if followup and followup.get("should_ask_followup") and followup.get("followup_question"):
            next_question = _insert_question(
                conn,
                interview_id,
                followup["followup_question"],
                followup.get("topic", "Follow-up"),
                total_asked + 1,
                is_followup=True,
            )
        elif asked_main_count < len(plan):
            planned_next = plan[asked_main_count]
            next_question = _insert_question(
                conn,
                interview_id,
                planned_next["question_text"],
                planned_next["topic"],
                total_asked + 1,
                is_followup=False,
            )

    return {
        "question_id": q_row["id"],
        "feedback": feedback,
        "next_question": next_question,
        "ready_to_complete": next_question is None,
        "workflow_trace": wf_result.get("trace", []),
    }


@router.post("/api/interviews/{interview_id}/next-question")
def next_question(interview_id: str, current_user: dict = Depends(get_current_user)):
    interview = _load_interview_owned(interview_id, current_user["id"])
    plan = loads_json(interview["plan"], [])

    with get_conn() as conn:
        pending = conn.execute(
            """
            SELECT q.* FROM interview_questions q
            LEFT JOIN interview_answers a ON a.question_id = q.id
            WHERE q.interview_id = ? AND a.id IS NULL
            ORDER BY q.sequence_number ASC LIMIT 1
            """,
            (interview_id,),
        ).fetchone()
        if pending:
            return {
                "id": pending["id"],
                "question_text": pending["question_text"],
                "topic": pending["topic"],
                "sequence_number": pending["sequence_number"],
                "is_followup": bool(pending["is_followup"]),
            }

        asked_main_count = conn.execute(
            "SELECT COUNT(*) AS c FROM interview_questions WHERE interview_id = ? AND is_followup = FALSE",
            (interview_id,),
        ).fetchone()["c"]
        total_asked = conn.execute(
            "SELECT COUNT(*) AS c FROM interview_questions WHERE interview_id = ?",
            (interview_id,),
        ).fetchone()["c"]

        if asked_main_count >= len(plan):
            return {"completed_all_planned": True, "next_question": None}

        planned = plan[asked_main_count]
        return _insert_question(
            conn,
            interview_id,
            planned["question_text"],
            planned["topic"],
            total_asked + 1,
            is_followup=False,
        )


@router.post("/api/interviews/{interview_id}/complete")
def complete_interview(interview_id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    interview = _load_interview_owned(interview_id, user_id)

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT q.question_text, q.topic, a.answer_text, a.scores, a.feedback
            FROM interview_questions q
            JOIN interview_answers a ON a.question_id = q.id
            WHERE q.interview_id = ? AND a.user_id = ?
            ORDER BY q.sequence_number ASC
            """,
            (interview_id, user_id),
        ).fetchall()

    if not rows:
        raise HTTPException(status_code=400, detail="Answer at least one question before completing the interview.")

    qa_records = []
    for r in rows:
        fb = loads_json(r["feedback"], {})
        qa_records.append(
            {
                "question": r["question_text"],
                "topic": r["topic"],
                "answer": r["answer_text"],
                "scores": loads_json(r["scores"], {}),
                "average_score": fb.get("average_score", 3.0),
            }
        )

    report = generate_interview_report(
        target_role=interview["target_role"],
        qa_records=qa_records,
        actor_type="user",
        actor_id=user_id,
    )
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE interviews
            SET status = 'completed', overall_score = ?, report = ?, completed_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (report.overall_score, dumps_json(report.model_dump()), now, interview_id, user_id),
        )
    return report.model_dump()


@router.get("/api/interviews/{interview_id}/report")
def get_interview_report(interview_id: str, current_user: dict = Depends(get_current_user)):
    row = _load_interview_owned(interview_id, current_user["id"])
    report = loads_json(row["report"], None)
    if not report:
        raise HTTPException(status_code=404, detail="Interview report not yet generated. Call /complete first.")
    return report
