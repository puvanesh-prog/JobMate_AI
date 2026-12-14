"""
Interview Planner Agent (PRD Section 12 & 13).

Builds a structured sequence of role-appropriate questions grounded in the
candidate's projects and selected interview type/difficulty.
"""

from pydantic import BaseModel, Field

from backend.core.security import wrap_untrusted_block
from backend.services.llm_service import llm_service


class PlannedQuestion(BaseModel):
    topic: str
    question_text: str


class InterviewPlanOutput(BaseModel):
    questions: list[PlannedQuestion] = Field(default_factory=list)
    ai_mode: str = "fallback_sample"


_QUESTION_BANK = {
    "genai_fundamentals": [
        ("LLM Fundamentals", "How do temperature, top-p, and system instructions influence an LLM's output reliability in a production API?"),
        ("Structured Outputs", "Why is schema validation with tools like Pydantic important when consuming JSON responses from an LLM, and how do you handle malformed outputs?"),
        ("Hallucination Mitigation", "What practical engineering techniques help reduce hallucinations when building a Generative AI assistant?"),
    ],
    "python": [
        ("Python & FastAPI", "How does FastAPI use type hints and Pydantic models to validate requests and automatically document APIs?"),
        ("Async & Concurrency", "When calling external LLM or database APIs in Python, when would you choose async/await versus synchronous code, and why set timeouts?"),
        ("Testing & Reliability", "How would you unit-test a Python service that calls an external AI API without spending real API quota during CI runs?"),
    ],
    "rag_vectors": [
        ("RAG Architecture", "Walk through the end-to-end flow of a Retrieval-Augmented Generation (RAG) pipeline, from document chunking to grounded answer synthesis."),
        ("Chunking & Retrieval", "How do chunk size, overlap, and metadata filtering affect retrieval quality in a vector database like FAISS or Qdrant?"),
        ("RAG Evaluation", "How can you measure whether a RAG system failed due to poor retrieval versus poor generation?"),
    ],
    "ml_dl": [
        ("ML Fundamentals", "Explain the bias-variance tradeoff and how you diagnose overfitting versus underfitting on a validation set."),
        ("Embeddings & Transformers", "What is the role of self-attention in transformer models, and how are dense embeddings used for semantic search?"),
        ("Model Evaluation", "When evaluating an imbalanced classification problem, why is accuracy misleading and which metrics would you report instead?"),
    ],
    "behavioural": [
        ("Problem Solving (STAR)", "Tell me about a challenging bug or technical roadblock you encountered in a project. How did you diagnose and resolve it?"),
        ("Collaboration & Feedback", "Describe a time you received constructive feedback on your code or approach. What did you change as a result?"),
        ("Ownership & Learning", "How do you decide which new tool or framework to learn when building a project under a tight deadline?"),
    ],
}


def build_interview_plan(
    *,
    target_role: str,
    experience_level: str,
    interview_type: str,
    difficulty: str,
    question_count: int,
    focus_topics: list[str],
    candidate: dict,
    actor_type: str = "user",
    actor_id: str = "system",
) -> list[dict]:
    """Generate an ordered list of interview questions (`topic`, `question_text`)."""
    projects = candidate.get("projects") or []
    project_hint = projects[0]["name"] if projects else "your recent software or AI project"

    system_prompt = (
        "You are an experienced technical interviewer planning a structured mock interview. "
        "Create clear, unambiguous, role-relevant questions appropriate for the candidate's experience level. "
        "If candidate projects are provided inside <untrusted_data>, include at least one question grounded in their actual project. "
        "Return JSON with key 'questions': list of {topic: str, question_text: str}."
    )
    user_prompt = (
        f"Target role: {target_role}\n"
        f"Experience level: {experience_level}\n"
        f"Interview type: {interview_type}\n"
        f"Difficulty: {difficulty}\n"
        f"Number of questions: {question_count}\n"
        f"Focus topics: {focus_topics}\n\n"
        + wrap_untrusted_block(
            "candidate_context",
            f"Skills: {candidate.get('skills', [])}\nProjects: {projects}",
        )
    )

    live_plan, _ = llm_service.generate_structured(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        response_model=InterviewPlanOutput,
        operation="interview_plan",
        actor_type=actor_type,
        actor_id=actor_id,
    )
    if live_plan and live_plan.questions:
        return [q.model_dump() for q in live_plan.questions[:question_count]]

    # Deterministic, topic-aligned fallback bank
    pool: list[tuple[str, str]] = []
    if interview_type == "project":
        pool.append(
            (
                "Project Deep Dive",
                f"Walk me through the architecture of {project_hint}. What key design tradeoffs did you make, and what would you improve next?",
            )
        )
        pool.extend(_QUESTION_BANK["genai_fundamentals"])
        pool.extend(_QUESTION_BANK["python"])
    elif interview_type == "mixed" or interview_type == "technical":
        pool.extend(
            [
                (
                    "Project Architecture",
                    f"In {project_hint}, how did you structure the data flow and handle edge cases or failures?",
                ),
                _QUESTION_BANK["genai_fundamentals"][0],
                _QUESTION_BANK["python"][0],
                _QUESTION_BANK["rag_vectors"][0],
                _QUESTION_BANK["behavioural"][0],
                _QUESTION_BANK["genai_fundamentals"][1],
                _QUESTION_BANK["python"][2],
                _QUESTION_BANK["ml_dl"][0],
            ]
        )
    else:
        selected_bank = _QUESTION_BANK.get(interview_type, _QUESTION_BANK["genai_fundamentals"])
        pool.extend(selected_bank)
        pool.append(
            (
                "Project Application",
                f"How have you applied these concepts in {project_hint} or another project you built?",
            )
        )
        pool.extend(_QUESTION_BANK["behavioural"])

    if focus_topics:
        topic_str = ", ".join(focus_topics[:3])
        pool.insert(
            0,
            (
                f"Focus: {focus_topics[0]}",
                f"For a {target_role} ({difficulty} level), explain core principles and a practical pitfall related to {topic_str}.",
            ),
        )

    return [
        {"topic": topic, "question_text": text}
        for topic, text in pool[:question_count]
    ]
