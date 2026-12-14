"""
Application Draft Agent (PRD Section 10 & 18.3).

Generates cover letter, short outreach message, answers to job-specific questions,
relevant project highlights, and resume tailoring tips grounded ONLY in verified
candidate data. Always labels outputs as AI-generated drafts requiring human approval.
"""

from backend.core.security import wrap_untrusted_block
from backend.schemas.models import ApplicationDraftOutput
from backend.services.llm_service import llm_service


def _fallback_draft(
    candidate: dict,
    job: dict,
    custom_questions: list[str],
) -> ApplicationDraftOutput:
    name = candidate.get("full_name") or "Candidate"
    skills = candidate.get("skills", []) or ["Python"]
    projects = candidate.get("projects", []) or []
    title = job.get("title") or "the open role"
    company = job.get("company") or "your team"

    req_skills = job.get("requirements", {}).get("required_skills", []) or []
    matched = [s for s in skills if s.lower() in {r.lower() for r in req_skills}] or skills[:4]

    proj_lines = []
    for p in projects[:2]:
        proj_lines.append(
            f"{p.get('name', 'Portfolio Project')}: {p.get('description', '')[:180]}"
        )
    if not proj_lines:
        proj_lines.append("Add a specific project from your profile to strengthen this section.")

    first_proj = projects[0]["name"] if projects else "my recent Python/AI portfolio project"
    first_proj_desc = projects[0].get("description", "") if projects else "building clean APIs and AI workflows"

    cover_letter = (
        f"Dear Hiring Team at {company},\n\n"
        f"I am excited to apply for the {title} position at {company}. "
        f"As an early-career developer working with {', '.join(matched[:5])}, I enjoy turning "
        f"Generative AI concepts into tested, maintainable backend services.\n\n"
        f"In particular, through {first_proj} ({first_proj_desc[:180]}), I gained hands-on "
        f"experience structuring reliable APIs, validating outputs, and writing automated tests. "
        f"I would welcome the opportunity to contribute this same engineering discipline to {company}.\n\n"
        f"Thank you for your time and consideration.\n\n"
        f"Sincerely,\n{name}"
    )

    short_message = (
        f"Hi {company} team — I applied for the {title} role. My background includes "
        f"{', '.join(matched[:4])} and hands-on work on {first_proj}. Looking forward to connecting!"
    )

    answers = []
    for q in custom_questions:
        ql = q.lower()
        if "project" in ql:
            ans = (
                f"One project I am proud of is {first_proj}, where I focused on {first_proj_desc[:220]} "
                f"using {', '.join(matched[:4])}."
            )
        else:
            ans = (
                f"The {title} role at {company} aligns closely with my focus on {', '.join(matched[:4])}, "
                f"and I am eager to grow by shipping production-quality AI features with your team."
            )
        answers.append({"question": q, "answer": ans})

    tailoring_tips = [
        f"Place your strongest matching skills ({', '.join(matched[:4])}) in the top third of your resume.",
        f"Include concrete outcomes or metrics for {first_proj} before submitting.",
        "Verify every claim in this draft matches your actual experience.",
    ]

    return ApplicationDraftOutput(
        cover_letter=cover_letter,
        short_message=short_message,
        answers=answers,
        project_highlights=proj_lines,
        tailoring_tips=tailoring_tips,
        draft_label="AI-generated draft (sample fallback) — review and confirm accuracy before submitting.",
        ai_mode="fallback_sample",
    )


def generate_application_draft(
    *,
    candidate: dict,
    job: dict,
    custom_questions: list[str],
    actor_type: str = "user",
    actor_id: str = "system",
) -> ApplicationDraftOutput:
    """Draft grounded application materials; never invent experience."""
    system_prompt = (
        "You are an ethical career application assistant. Draft tailored application materials "
        "using ONLY facts present in the candidate profile and job description inside <untrusted_data>. "
        "NEVER fabricate jobs, degrees, metrics, or skills. "
        "Return JSON with keys: cover_letter (str), short_message (str), "
        "answers (list of {question, answer}), project_highlights (list[str]), tailoring_tips (list[str])."
    )
    user_prompt = (
        f"Questions to answer: {custom_questions}\n\n"
        + wrap_untrusted_block("candidate_profile", str(candidate))
        + "\n\n"
        + wrap_untrusted_block("job_listing", str(job))
    )

    live_result, _ = llm_service.generate_structured(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        response_model=ApplicationDraftOutput,
        operation="application_draft",
        actor_type=actor_type,
        actor_id=actor_id,
    )
    if live_result is not None:
        live_result.draft_label = "AI-generated draft — review and verify accuracy before submitting."
        return live_result
    return _fallback_draft(candidate, job, custom_questions)
