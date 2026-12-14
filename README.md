# JobMate AI — Career Assistant & Mock-Interview Platform (MVP)

An ethical, human-in-the-loop Generative AI career assistant and mock-interview platform built with **FastAPI**, **Pydantic v2**, a **LangGraph-style `StateGraph` workflow engine**, **Gemini / Ollama / graceful fallback**, **SQLite + Supabase PostgreSQL/RLS schema**, and a responsive multi-route web frontend.

---

## Key Capabilities

1. **Public Landing & Isolated Live Demo (`/`, `/demo`)**
   - Visitors can try resume-job matching, application draft preview, and a 3–5 question mock interview with fictional candidate **Alex Developer** without creating an account.
   - Enforces per-session TTL expiry, request quotas, IP rate limits, and disables real submissions.
2. **Authentication & Candidate Profile (`/signup`, `/login`, `/forgot-password`, `/dashboard`)**
   - PBKDF2-HMAC-SHA256 password hashing + HS256 JWT tokens + strict `user_id` ownership checks (plus a full PostgreSQL/Supabase schema with Row Level Security in `backend/database/schema.sql`).
   - Private resume uploads (`.pdf`, `.docx`, `.txt` up to 5 MB) with conservative extraction that flags `needs_confirmation` instead of inventing or overwriting user data.
3. **Permitted Job Discovery & Resume-Job Matching**
   - Fetches jobs from the permitted public **Remotive API** (with sample catalog fallback) or accepts pasted job descriptions.
   - Deduplicates listings, computes explainable relevance scores, and separates **matching**, **weakly evidenced**, and **missing** skills.
   - Wraps untrusted resume/job text in `<untrusted_data>` delimiters to mitigate prompt injection.
4. **Application Assistant with Mandatory Approval Gate**
   - Generates grounded cover letters, short messages, and role answers labelled as AI drafts.
   - Enforces explicit `/approve` confirmation before `/record-submission` and caps submissions at `DAILY_APPLICATION_LIMIT` (default 15, hard cap 20 per 24h).
5. **AI Mock Interviewer & Final Reports**
   - Supports 8 interview types, adaptive follow-up questions via `interview_turn_workflow`, optional browser Web Speech API voice input/TTS, 6-dimension rubric scoring (1–5), and a structured study-plan report.

---

## Quick Start (Local Development)

```powershell
cd e:\JobMate_AI
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```

Then open:
- Landing Page: `http://localhost:8000/`
- Public Live Demo: `http://localhost:8000/demo`
- Interactive Swagger API Docs: `http://localhost:8000/docs`

### Optional Live AI Configuration
Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` (or configure `LLM_PROVIDER=ollama`). When no API key is configured or quota is exhausted, JobMate AI cleanly falls back to deterministic sample/heuristic responses and labels them as `Sample / Fallback Output`.

---

## Running Automated Tests

```powershell
cd e:\JobMate_AI
.\.venv\Scripts\pytest.exe -v
```
