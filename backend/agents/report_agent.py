"""
Report Agent (PRD Section 12.7).

Aggregates evaluated answers from an interview session into a comprehensive,
plain-language performance report and personalised study plan.
"""

from backend.core.security import wrap_untrusted_block
from backend.database.db import utc_now_iso
from backend.schemas.models import InterviewReport
from backend.services.llm_service import llm_service


def generate_interview_report(
    *,
    target_role: str,
    qa_records: list[dict],
    actor_type: str = "user",
    actor_id: str = "system",
) -> InterviewReport:
    """Compile rubric scores and feedback across all answered questions."""
    dims = (
        "correctness",
        "relevance",
        "clarity",
        "depth",
        "practical_understanding",
        "communication",
    )
    totals = {d: 0.0 for d in dims}
    count = max(1, len(qa_records))

    for item in qa_records:
        scores = item.get("scores") or {}
        for d in dims:
            totals[d] += float(scores.get(d, 3))

    category_scores = {d: round(totals[d] / count, 2) for d in dims}
    overall_score = round(sum(category_scores.values()) / len(dims), 2)

    sorted_dims = sorted(category_scores.items(), key=lambda kv: kv[1], reverse=True)
    strongest = [f"{k.replace('_', ' ').title()} ({v}/5)" for k, v in sorted_dims[:2]]
    weakest = [f"{k.replace('_', ' ').title()} ({v}/5)" for k, v in sorted_dims[-2:]]

    topics_seen = [item.get("topic", "General") for item in qa_records]
    low_topics = [
        item.get("topic", "General")
        for item in qa_records
        if float(item.get("average_score", 3.0)) < 3.6
    ]

    system_prompt = (
        "You are a career coach compiling a final mock-interview report. "
        "Synthesise the candidate's rubric scores and feedback into constructive strengths, "
        "improvement areas, repeated gaps, and a practical 3-step study plan. "
        "Return JSON matching InterviewReport fields."
    )
    user_prompt = (
        f"Target role: {target_role}\n"
        f"Questions completed: {len(qa_records)}\n"
        f"Computed category_scores: {category_scores}\n"
        f"Computed overall_score: {overall_score}\n\n"
        + wrap_untrusted_block("qa_summary", str(qa_records)[:5000])
    )

    live, _ = llm_service.generate_structured(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        response_model=InterviewReport,
        operation="interview_report",
        actor_type=actor_type,
        actor_id=actor_id,
    )
    if live is not None:
        live.overall_score = overall_score
        live.category_scores = category_scores
        live.questions_completed = len(qa_records)
        return live

    study_plan = [
        f"Review core concepts and failure modes for: {', '.join(low_topics[:2] or topics_seen[:2])}.",
        "Practise answering out loud using the 3-step format: Definition -> Concrete Project Example -> Tradeoff.",
        "Build or refine one small end-to-end demo (FastAPI + Pydantic + tests) so you can cite exact implementation choices.",
    ]
    next_session = (
        f"Focused {low_topics[0]} drill (medium difficulty)"
        if low_topics
        else f"Hard-mode mixed interview for {target_role}"
    )

    return InterviewReport(
        target_role=target_role,
        interview_date=utc_now_iso()[:10],
        questions_completed=len(qa_records),
        overall_score=overall_score,
        category_scores=category_scores,
        strongest_areas=strongest,
        improvement_areas=weakest,
        repeated_gaps=(
            [f"Needs deeper concrete examples in: {', '.join(dict.fromkeys(low_topics))}"]
            if low_topics
            else ["No repeated critical gaps — continue practising concise tradeoff explanations."]
        ),
        study_plan=study_plan,
        recommended_next_session=next_session,
        ai_mode="fallback_sample",
    )
