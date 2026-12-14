"""
Resume file validation, private storage, text extraction, and conservative parsing.

Follows PRD Section 7.2 & 7.3:
- Validates file extension (.pdf, .docx, .txt) and size (<= 5 MB).
- Stores uploaded files privately under backend/storage/resumes/<user_id>/.
- Preserves uncertainty (`needs_confirmation`) instead of fabricating profile data.
"""

from io import BytesIO
from pathlib import Path
import re
import uuid

from docx import Document
from pypdf import PdfReader

from backend.core.config import get_settings
from backend.schemas.models import EducationItem, ParsedResumeData, ProjectItem

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB

KNOWN_SKILLS = [
    "Python",
    "FastAPI",
    "Django",
    "Flask",
    "LangGraph",
    "LangChain",
    "Gemini",
    "OpenAI",
    "Ollama",
    "RAG",
    "Vector Databases",
    "FAISS",
    "Chroma",
    "Pinecone",
    "Qdrant",
    "PostgreSQL",
    "Supabase",
    "SQLite",
    "SQL",
    "PyTorch",
    "TensorFlow",
    "Scikit-Learn",
    "Transformers",
    "Hugging Face",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Git",
    "GitHub Actions",
    "REST APIs",
    "Pydantic",
    "Pytest",
    "JavaScript",
    "TypeScript",
    "React",
    "Streamlit",
    "HTML",
    "CSS",
    "Prompt Engineering",
    "Evaluation",
    "Machine Learning",
    "Deep Learning",
    "NLP",
]


def validate_resume_upload(filename: str, content: bytes) -> str:
    """Validate filename extension and file size; return lowercase extension."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Allowed formats: PDF, DOCX, TXT."
        )
    if not content:
        raise ValueError("Uploaded resume file is empty.")
    if len(content) > MAX_RESUME_BYTES:
        raise ValueError("Resume file exceeds the 5 MB size limit.")
    return ext


def save_private_resume_file(user_id: str, filename: str, content: bytes) -> str:
    """Persist uploaded resume in a user-scoped private directory."""
    settings = get_settings()
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(filename).name)[:100]
    user_dir = Path(settings.STORAGE_PATH) / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    target = user_dir / f"{uuid.uuid4().hex[:12]}_{safe_name}"
    target.write_bytes(content)
    return str(target)


def extract_text_from_resume(ext: str, content: bytes) -> str:
    """Extract plain text from PDF, DOCX, or TXT bytes."""
    if ext == ".txt":
        return content.decode("utf-8", errors="replace").strip()

    if ext == ".pdf":
        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()

    if ext == ".docx":
        doc = Document(BytesIO(content))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paragraphs).strip()

    raise ValueError(f"Unsupported extension: {ext}")


def parse_resume_text(text: str) -> ParsedResumeData:
    """
    Extract structured candidate fields conservatively from resume text.
    Uncertain or missing sections are flagged in `needs_confirmation`.
    """
    needs_confirmation: list[str] = []

    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    contact_email = email_match.group(0) if email_match else ""
    if not contact_email:
        needs_confirmation.append("email")

    phone_match = re.search(r"(?:\+?\d[\d\s\-()]{7,}\d)", text)
    phone = phone_match.group(0).strip() if phone_match else ""

    lowered = text.lower()
    skills = [
        skill
        for skill in KNOWN_SKILLS
        if re.search(rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])", lowered)
    ]
    if not skills:
        needs_confirmation.append("skills (no standard technical keywords detected)")

    # Extract summary from first meaningful non-contact lines or Summary section
    summary = ""
    summary_match = re.search(
        r"(?im)^(?:summary|profile|about)\s*[:\-]?\s*\n+(.+?)(?:\n\s*\n|\Z)",
        text,
        flags=re.DOTALL,
    )
    if summary_match:
        summary = " ".join(summary_match.group(1).split())[:500]
    else:
        needs_confirmation.append("summary (please review or write a short summary)")

    # Extract education lines conservatively
    education: list[EducationItem] = []
    for line in text.splitlines():
        if re.search(r"\b(B\.?Tech|B\.?E\.?|B\.?Sc|M\.?Sc|M\.?Tech|Bachelor|Master|University|College)\b", line, re.I):
            year_match = re.search(r"\b(20\d{2}|19\d{2})\b", line)
            education.append(
                EducationItem(
                    institution=line.strip()[:120],
                    degree="Detected from resume — please verify degree title",
                    year=year_match.group(0) if year_match else "",
                )
            )
            if len(education) >= 3:
                break
    if not education:
        needs_confirmation.append("education")

    # Extract project hints conservatively
    projects: list[ProjectItem] = []
    proj_section = re.search(
        r"(?is)\bprojects?\b\s*[:\-]?\s*(.+?)(?:\n\s*(?:education|experience|skills|certifications)\b|\Z)",
        text,
    )
    if proj_section:
        raw_lines = [ln.strip("•-* \t") for ln in proj_section.group(1).splitlines() if len(ln.strip()) > 6]
        for ln in raw_lines[:4]:
            title = ln.split(":")[0].split("-")[0].strip()[:80]
            projects.append(
                ProjectItem(
                    name=title or "Extracted Project",
                    description=ln[:300],
                    technologies=[s for s in skills if s.lower() in ln.lower()][:5],
                )
            )
    if not projects:
        needs_confirmation.append("projects (add project details for stronger matching)")

    # Certifications
    certifications: list[str] = []
    for line in text.splitlines():
        if re.search(r"\b(certified|certification|certificate|coursera|aws|gcp)\b", line, re.I):
            certifications.append(line.strip()[:120])
            if len(certifications) >= 4:
                break

    return ParsedResumeData(
        contact_email=contact_email,
        phone=phone,
        summary=summary,
        skills=skills,
        education=education,
        projects=projects,
        experience=[],
        certifications=certifications,
        needs_confirmation=needs_confirmation,
    )
