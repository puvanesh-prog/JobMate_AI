"""Typed Pydantic v2 models covering Auth, Profile, Jobs, Applications, Interviews, and Demo."""

from typing import Literal
from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
class SignUpRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=8)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match.")
        return v


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str
    role: str = "user"


# ---------------------------------------------------------------------------
# Candidate Profile & Resume
# ---------------------------------------------------------------------------
class ProjectItem(BaseModel):
    name: str
    description: str = ""
    technologies: list[str] = Field(default_factory=list)
    url: str = ""


class EducationItem(BaseModel):
    institution: str
    degree: str
    year: str = ""


class ExperienceItem(BaseModel):
    company: str
    role: str
    duration: str = ""
    highlights: list[str] = Field(default_factory=list)


class JobPreferences(BaseModel):
    preferred_titles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    work_mode: Literal["remote", "hybrid", "onsite", "any"] = "any"
    experience_level: Literal["entry", "junior", "mid", "senior"] = "entry"
    min_salary: int | None = None
    max_salary: int | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=120)
    summary: str | None = Field(default=None, max_length=2000)
    education: list[EducationItem] | None = None
    skills: list[str] | None = None
    projects: list[ProjectItem] | None = None
    certifications: list[str] | None = None
    experience: list[ExperienceItem] | None = None
    preferences: JobPreferences | None = None
    confirmed_fields: list[str] | None = None
    notification_prefs: dict[str, bool] | None = None


class ParsedResumeData(BaseModel):
    contact_email: str = ""
    phone: str = ""
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    needs_confirmation: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Jobs & Matching
# ---------------------------------------------------------------------------
class ManualJobCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    company: str = Field(..., min_length=1, max_length=120)
    location: str = "Remote"
    work_mode: Literal["remote", "hybrid", "onsite"] = "remote"
    description: str = Field(..., min_length=20, max_length=15000)
    job_url: str = ""
    required_skills: list[str] = Field(default_factory=list)
    experience_level: str = "entry"


class JobDiscoverRequest(BaseModel):
    query: str = "python generative ai"
    limit: int = Field(default=8, ge=1, le=20)
    use_live_source: bool = True


class MatchAnalysis(BaseModel):
    score: int = Field(..., ge=0, le=100)
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    weakly_evidenced_skills: list[str] = Field(default_factory=list)
    relevant_projects: list[str] = Field(default_factory=list)
    resume_improvements: list[str] = Field(default_factory=list)
    recommendation: Literal["apply", "review", "deprioritise"] = "review"
    explanation: str
    ai_mode: Literal["live_llm", "fallback_sample"] = "fallback_sample"


class MatchCorrectionRequest(BaseModel):
    matching_skills: list[str] | None = None
    missing_skills: list[str] | None = None
    weakly_evidenced_skills: list[str] | None = None
    explanation: str | None = None
    recommendation: Literal["apply", "review", "deprioritise"] | None = None


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
APPLICATION_STATUSES = (
    "Discovered",
    "Saved",
    "Drafting",
    "Ready for review",
    "Applied",
    "Assessment",
    "Interview",
    "Offer",
    "Rejected",
    "Withdrawn",
    "Unknown",
)


class ApplicationDraftRequest(BaseModel):
    job_id: str
    custom_questions: list[str] = Field(
        default_factory=lambda: [
            "Why are you interested in this role?",
            "Describe a Generative AI or Python project you built.",
        ]
    )


class ApplicationDraftOutput(BaseModel):
    cover_letter: str
    short_message: str
    answers: list[dict[str, str]]
    project_highlights: list[str]
    tailoring_tips: list[str]
    draft_label: str = "AI-generated draft — review and verify accuracy before submitting."
    ai_mode: Literal["live_llm", "fallback_sample"] = "fallback_sample"


class ApplicationUpdateRequest(BaseModel):
    status: str | None = None
    cover_letter: str | None = None
    short_message: str | None = None
    answers: list[dict[str, str]] | None = None


class RecordSubmissionRequest(BaseModel):
    external_reference: str = ""
    confirmed_accurate: bool = True


# ---------------------------------------------------------------------------
# AI Interviewer
# ---------------------------------------------------------------------------
class InterviewCreateRequest(BaseModel):
    target_role: str = Field(..., min_length=2, max_length=120)
    experience_level: Literal["entry", "junior", "mid"] = "entry"
    interview_type: Literal[
        "technical",
        "genai_fundamentals",
        "python",
        "ml_dl",
        "rag_vectors",
        "project",
        "behavioural",
        "mixed",
    ] = "mixed"
    question_count: int = Field(default=4, ge=2, le=8)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    focus_topics: list[str] = Field(default_factory=list)


class InterviewAnswerRequest(BaseModel):
    question_id: str | None = None
    answer_text: str = Field(..., min_length=5, max_length=5000)


class RubricScores(BaseModel):
    correctness: int = Field(..., ge=1, le=5)
    relevance: int = Field(..., ge=1, le=5)
    clarity: int = Field(..., ge=1, le=5)
    depth: int = Field(..., ge=1, le=5)
    practical_understanding: int = Field(..., ge=1, le=5)
    communication: int = Field(..., ge=1, le=5)


class AnswerFeedback(BaseModel):
    scores: RubricScores
    average_score: float
    what_was_good: str
    what_was_incorrect_or_missing: str
    how_to_improve: str
    example_answer_learning_aid: str
    suggested_followup_topic: str
    ai_mode: Literal["live_llm", "fallback_sample"] = "fallback_sample"


class InterviewReport(BaseModel):
    target_role: str
    interview_date: str
    questions_completed: int
    overall_score: float
    category_scores: dict[str, float]
    strongest_areas: list[str]
    improvement_areas: list[str]
    repeated_gaps: list[str]
    study_plan: list[str]
    recommended_next_session: str
    ai_mode: Literal["live_llm", "fallback_sample"] = "fallback_sample"


# ---------------------------------------------------------------------------
# Public Demo
# ---------------------------------------------------------------------------
class DemoSessionCreateRequest(BaseModel):
    email: EmailStr | None = None
    email_consent: bool = False


class DemoMatchRequest(BaseModel):
    session_id: str
    sample_job_id: str


class DemoDraftRequest(BaseModel):
    session_id: str
    sample_job_id: str


class DemoInterviewStartRequest(BaseModel):
    session_id: str
    target_role: str = "Junior Generative AI Engineer"
    question_count: int = Field(default=3, ge=3, le=5)


class DemoInterviewAnswerRequest(BaseModel):
    session_id: str
    question_id: str | None = None
    answer_text: str = Field(..., min_length=5, max_length=3000)
