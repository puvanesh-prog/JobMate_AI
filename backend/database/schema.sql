-- ============================================================================
-- JobMate AI — Supabase PostgreSQL Schema (Custom FastAPI Auth + RLS)
-- ============================================================================
-- Safe to run repeatedly in the Supabase SQL Editor (PostgreSQL 15+).
--
-- Security Note:
-- - JobMate AI implements custom authentication in FastAPI using `public.users`,
--   PBKDF2-HMAC-SHA256 password hashes, and HS256 JWTs (NOT `auth.users`).
-- - The FastAPI backend connects using `DATABASE_URL` (a privileged PostgreSQL
--   connection) and enforces row-level ownership in every query via `user_id`.
-- - Row Level Security (RLS) is enabled on every public table below to lock down
--   direct Supabase PostgREST (`anon` / `authenticated`) Data API access so
--   sensitive tables (`users`, `password_reset_tokens`, `demo_sessions`,
--   `scheduler_leases`, `usage_metrics`) cannot be read or modified via public
--   Supabase client keys.
-- ============================================================================

-- 1. Users (Custom FastAPI Authentication)
CREATE TABLE IF NOT EXISTS public.users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Password Reset Tokens
CREATE TABLE IF NOT EXISTS public.password_reset_tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    used BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Candidate Profiles
CREATE TABLE IF NOT EXISTS public.profiles (
    id TEXT PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    education JSONB NOT NULL DEFAULT '[]'::jsonb,
    skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    projects JSONB NOT NULL DEFAULT '[]'::jsonb,
    certifications JSONB NOT NULL DEFAULT '[]'::jsonb,
    experience JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferences JSONB NOT NULL DEFAULT '{}'::jsonb,
    confirmed_fields JSONB NOT NULL DEFAULT '[]'::jsonb,
    notification_prefs JSONB NOT NULL DEFAULT '{"email_enabled": true, "on_draft_ready": true, "on_submission": true, "on_discovery": false}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4. Uploaded Resumes (metadata; file storage migration handled separately)
CREATE TABLE IF NOT EXISTS public.resumes (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    parsed_text TEXT NOT NULL DEFAULT '',
    parsed_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 5. Discovered / Imported Jobs
CREATE TABLE IF NOT EXISTS public.jobs (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT 'Remote',
    work_mode TEXT NOT NULL DEFAULT 'remote',
    description TEXT NOT NULL,
    job_url TEXT NOT NULL DEFAULT '',
    requirements JSONB NOT NULL DEFAULT '{}'::jsonb,
    discovered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_verified_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, external_id)
);

-- 6. Resume-Job Matches
CREATE TABLE IF NOT EXISTS public.job_matches (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    score INTEGER NOT NULL CHECK (score >= 0 AND score <= 100),
    matching_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    weak_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    relevant_projects JSONB NOT NULL DEFAULT '[]'::jsonb,
    improvements JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendation TEXT NOT NULL DEFAULT 'review',
    explanation TEXT NOT NULL DEFAULT '',
    ai_mode TEXT NOT NULL DEFAULT 'fallback_sample',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 7. Job Applications
CREATE TABLE IF NOT EXISTS public.applications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'Drafting',
    cover_letter TEXT NOT NULL DEFAULT '',
    short_message TEXT NOT NULL DEFAULT '',
    answers JSONB NOT NULL DEFAULT '[]'::jsonb,
    project_highlights JSONB NOT NULL DEFAULT '[]'::jsonb,
    tailoring_tips JSONB NOT NULL DEFAULT '[]'::jsonb,
    approved_at TIMESTAMPTZ,
    submitted_at TIMESTAMPTZ,
    external_reference TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 8. Application Events (Audit Timeline)
CREATE TABLE IF NOT EXISTS public.application_events (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL REFERENCES public.applications(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 9. Mock Interviews
CREATE TABLE IF NOT EXISTS public.interviews (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    target_role TEXT NOT NULL,
    experience_level TEXT NOT NULL DEFAULT 'entry',
    interview_type TEXT NOT NULL DEFAULT 'mixed',
    difficulty TEXT NOT NULL DEFAULT 'medium',
    question_count INTEGER NOT NULL DEFAULT 5,
    focus_topics JSONB NOT NULL DEFAULT '[]'::jsonb,
    plan JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'in_progress',
    overall_score DOUBLE PRECISION,
    report JSONB,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);

-- 10. Interview Questions
CREATE TABLE IF NOT EXISTS public.interview_questions (
    id TEXT PRIMARY KEY,
    interview_id TEXT NOT NULL REFERENCES public.interviews(id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,
    topic TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    is_followup BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 11. Interview Answers & Rubric Evaluations
CREATE TABLE IF NOT EXISTS public.interview_answers (
    id TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES public.interview_questions(id) ON DELETE CASCADE,
    interview_id TEXT NOT NULL REFERENCES public.interviews(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    answer_text TEXT NOT NULL,
    scores JSONB NOT NULL DEFAULT '{}'::jsonb,
    feedback JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 12. Notification Logs (Idempotent Delivery Log)
CREATE TABLE IF NOT EXISTS public.notification_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    event_key TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'email',
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    provider_reference TEXT NOT NULL DEFAULT '',
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 13. Public Demo Sessions (Strictly Isolated from Registered Users)
CREATE TABLE IF NOT EXISTS public.demo_sessions (
    id TEXT PRIMARY KEY,
    email TEXT,
    email_consent BOOLEAN NOT NULL DEFAULT FALSE,
    state JSONB NOT NULL DEFAULT '{}'::jsonb,
    request_count INTEGER NOT NULL DEFAULT 0,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 14. Scheduler Leases
CREATE TABLE IF NOT EXISTS public.scheduler_leases (
    job_name TEXT PRIMARY KEY,
    locked_until TIMESTAMPTZ,
    last_success_at TIMESTAMPTZ,
    last_status TEXT NOT NULL DEFAULT 'idle'
);

-- 15. AI Usage Metrics
CREATE TABLE IF NOT EXISTS public.usage_metrics (
    id TEXT PRIMARY KEY,
    actor_type TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    ai_mode TEXT NOT NULL,
    tokens_estimated INTEGER NOT NULL DEFAULT 0,
    success BOOLEAN NOT NULL DEFAULT TRUE,
    error_message TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================================
-- Indexes
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id ON public.password_reset_tokens (user_id);
CREATE INDEX IF NOT EXISTS idx_resumes_user_created ON public.resumes (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_discovered_at ON public.jobs (discovered_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_job_url ON public.jobs (job_url) WHERE job_url <> '';
CREATE INDEX IF NOT EXISTS idx_job_matches_user_created ON public.job_matches (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_applications_user_updated ON public.applications (user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_applications_user_submitted ON public.applications (user_id, submitted_at);
CREATE INDEX IF NOT EXISTS idx_application_events_app_user ON public.application_events (application_id, user_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_interviews_user_started ON public.interviews (user_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_interview_questions_iv_seq ON public.interview_questions (interview_id, sequence_number ASC);
CREATE INDEX IF NOT EXISTS idx_interview_answers_iv ON public.interview_answers (interview_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_interview_answers_question_id ON public.interview_answers (question_id);
CREATE INDEX IF NOT EXISTS idx_notification_logs_user_created ON public.notification_logs (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_demo_sessions_expires_at ON public.demo_sessions (expires_at);
CREATE INDEX IF NOT EXISTS idx_usage_metrics_op_mode ON public.usage_metrics (operation, ai_mode);

-- ============================================================================
-- Row Level Security (RLS) Policies (Defense-in-Depth for PostgREST Data API)
-- ============================================================================
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.password_reset_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.application_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interview_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interview_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notification_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.demo_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scheduler_leases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.usage_metrics ENABLE ROW LEVEL SECURITY;

-- Note: users, password_reset_tokens, demo_sessions, scheduler_leases, and
-- usage_metrics intentionally have NO permissive anon/authenticated policies,
-- denying all public PostgREST Data API access by default.

DROP POLICY IF EXISTS "profiles_owner_all" ON public.profiles;
CREATE POLICY "profiles_owner_all" ON public.profiles
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = id);

DROP POLICY IF EXISTS "resumes_owner_all" ON public.resumes;
CREATE POLICY "resumes_owner_all" ON public.resumes
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);

DROP POLICY IF EXISTS "jobs_authenticated_read" ON public.jobs;
CREATE POLICY "jobs_authenticated_read" ON public.jobs
    FOR SELECT
    USING (current_setting('request.jwt.claim.role', true) = 'authenticated');

DROP POLICY IF EXISTS "job_matches_owner_all" ON public.job_matches;
CREATE POLICY "job_matches_owner_all" ON public.job_matches
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);

DROP POLICY IF EXISTS "applications_owner_all" ON public.applications;
CREATE POLICY "applications_owner_all" ON public.applications
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);

DROP POLICY IF EXISTS "application_events_owner_all" ON public.application_events;
CREATE POLICY "application_events_owner_all" ON public.application_events
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);

DROP POLICY IF EXISTS "interviews_owner_all" ON public.interviews;
CREATE POLICY "interviews_owner_all" ON public.interviews
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);

DROP POLICY IF EXISTS "interview_questions_owner_read" ON public.interview_questions;
CREATE POLICY "interview_questions_owner_read" ON public.interview_questions
    FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.interviews i
            WHERE i.id = interview_questions.interview_id
              AND i.user_id = nullif(current_setting('request.jwt.claim.sub', true), '')
        )
    );

DROP POLICY IF EXISTS "interview_answers_owner_all" ON public.interview_answers;
CREATE POLICY "interview_answers_owner_all" ON public.interview_answers
    FOR ALL
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id)
    WITH CHECK (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);

DROP POLICY IF EXISTS "notification_logs_owner_read" ON public.notification_logs;
CREATE POLICY "notification_logs_owner_read" ON public.notification_logs
    FOR SELECT
    USING (nullif(current_setting('request.jwt.claim.sub', true), '') = user_id);
