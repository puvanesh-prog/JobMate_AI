"""Fictional, clearly-labelled sample candidate and job data for the Public Demo and offline fallback."""

SAMPLE_CANDIDATE = {
    "full_name": "Alex Developer",
    "email": "alex.developer@example.com",
    "location": "Bengaluru, India (Open to Remote)",
    "summary": (
        "Computer Science graduate focused on Python backend development, LLM APIs, "
        "Retrieval-Augmented Generation (RAG), and FastAPI services. Built two hands-on "
        "Generative AI portfolio projects using Pydantic and vector search."
    ),
    "education": [
        {
            "institution": "National Institute of Technology",
            "degree": "B.Tech in Computer Science & Engineering",
            "year": "2026",
        }
    ],
    "skills": [
        "Python",
        "FastAPI",
        "Pydantic",
        "RAG",
        "LangGraph",
        "Gemini",
        "PostgreSQL",
        "SQLite",
        "FAISS",
        "Pytest",
        "Git",
        "REST APIs",
    ],
    "projects": [
        {
            "name": "DocuQuery RAG Assistant",
            "description": (
                "Built a FastAPI + FAISS retrieval-augmented Q&A service that chunks PDF "
                "manuals, cites source pages, and validates structured JSON answers."
            ),
            "technologies": ["Python", "FastAPI", "FAISS", "Gemini", "Pydantic"],
        },
        {
            "name": "CodeReview Triage Bot",
            "description": (
                "Created an automated GitHub PR summary workflow with bounded retries "
                "and unit-tested prompt templates."
            ),
            "technologies": ["Python", "GitHub Actions", "Pytest", "REST APIs"],
        },
    ],
    "certifications": ["Google AI Essentials (Sample)"],
    "preferences": {
        "preferred_titles": [
            "Junior Generative AI Engineer",
            "Entry-Level Python & AI Engineer",
            "Associate LLM Backend Developer",
        ],
        "preferred_locations": ["Remote", "Bengaluru"],
        "work_mode": "remote",
        "experience_level": "entry",
    },
    "is_sample_data": True,
}


SAMPLE_JOBS = [
    {
        "id": "sample-genai-1",
        "source": "sample_catalog",
        "external_id": "sample-genai-1",
        "title": "Junior Generative AI Engineer",
        "company": "NovaMind Labs (Sample)",
        "location": "Remote",
        "work_mode": "remote",
        "description": (
            "Join NovaMind Labs to build reliable LLM-powered features in Python and FastAPI. "
            "You will implement RAG pipelines using vector databases (FAISS or Qdrant), "
            "validate structured outputs with Pydantic, write automated Pytest suites, "
            "and collaborate on prompt evaluation and LangGraph agent workflows. "
            "Docker and cloud deployment familiarity is a plus."
        ),
        "job_url": "https://example.com/jobs/junior-genai-engineer",
        "requirements": {
            "required_skills": ["Python", "FastAPI", "RAG", "Pydantic", "Pytest", "LangGraph", "Vector Databases", "Docker"],
            "experience_level": "entry",
            "employment_type": "Full-time",
        },
    },
    {
        "id": "sample-python-2",
        "source": "sample_catalog",
        "external_id": "sample-python-2",
        "title": "Entry-Level AI Backend Developer",
        "company": "FinSight Analytics (Sample)",
        "location": "Bengaluru / Hybrid",
        "work_mode": "hybrid",
        "description": (
            "We are hiring an early-career Python backend developer to build REST APIs, "
            "integrate Gemini or OpenAI models, manage PostgreSQL/Supabase schemas, and "
            "build safe guardrails around document extraction pipelines. Knowledge of "
            "GitHub Actions and SQL indexing is preferred."
        ),
        "job_url": "https://example.com/jobs/entry-ai-backend",
        "requirements": {
            "required_skills": ["Python", "REST APIs", "FastAPI", "PostgreSQL", "Supabase", "Gemini", "GitHub Actions"],
            "experience_level": "entry",
            "employment_type": "Full-time",
        },
    },
    {
        "id": "sample-ml-3",
        "source": "sample_catalog",
        "external_id": "sample-ml-3",
        "title": "Associate ML & NLP Engineer",
        "company": "LingoFlow Systems (Sample)",
        "location": "Remote",
        "work_mode": "remote",
        "description": (
            "Work on fine-tuning transformer models with PyTorch and Hugging Face, "
            "building evaluation harnesses, and deploying NLP microservices with Docker "
            "and Kubernetes. Strong Python and machine learning fundamentals required."
        ),
        "job_url": "https://example.com/jobs/associate-ml-nlp",
        "requirements": {
            "required_skills": ["Python", "PyTorch", "Hugging Face", "Transformers", "NLP", "Docker", "Kubernetes"],
            "experience_level": "junior",
            "employment_type": "Full-time",
        },
    },
]
