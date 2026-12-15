"""PostgreSQL DDL statements matching `backend/database/schema.sql` for `init_db()`."""

POSTGRES_CORE_DDL_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS password_reset_tokens (
        token TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        expires_at TIMESTAMPTZ NOT NULL,
        used BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS profiles (
        id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS resumes (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        file_path TEXT NOT NULL,
        original_filename TEXT NOT NULL,
        parsed_text TEXT NOT NULL DEFAULT '',
        parsed_data JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS jobs (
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS job_matches (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS applications (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS application_events (
        id TEXT PRIMARY KEY,
        application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        event_type TEXT NOT NULL,
        details JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS interviews (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS interview_questions (
        id TEXT PRIMARY KEY,
        interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
        question_text TEXT NOT NULL,
        topic TEXT NOT NULL,
        sequence_number INTEGER NOT NULL,
        is_followup BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS interview_answers (
        id TEXT PRIMARY KEY,
        question_id TEXT NOT NULL REFERENCES interview_questions(id) ON DELETE CASCADE,
        interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        answer_text TEXT NOT NULL,
        scores JSONB NOT NULL DEFAULT '{}'::jsonb,
        feedback JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notification_logs (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS demo_sessions (
        id TEXT PRIMARY KEY,
        email TEXT,
        email_consent BOOLEAN NOT NULL DEFAULT FALSE,
        state JSONB NOT NULL DEFAULT '{}'::jsonb,
        request_count INTEGER NOT NULL DEFAULT 0,
        expires_at TIMESTAMPTZ NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scheduler_leases (
        job_name TEXT PRIMARY KEY,
        locked_until TIMESTAMPTZ,
        last_success_at TIMESTAMPTZ,
        last_status TEXT NOT NULL DEFAULT 'idle'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS usage_metrics (
        id TEXT PRIMARY KEY,
        actor_type TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        operation TEXT NOT NULL,
        ai_mode TEXT NOT NULL,
        tokens_estimated INTEGER NOT NULL DEFAULT 0,
        success BOOLEAN NOT NULL DEFAULT TRUE,
        error_message TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id ON password_reset_tokens (user_id)",
    "CREATE INDEX IF NOT EXISTS idx_resumes_user_created ON resumes (user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_discovered_at ON jobs (discovered_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_job_url ON jobs (job_url) WHERE job_url <> ''",
    "CREATE INDEX IF NOT EXISTS idx_job_matches_user_created ON job_matches (user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_applications_user_updated ON applications (user_id, updated_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_applications_user_submitted ON applications (user_id, submitted_at)",
    "CREATE INDEX IF NOT EXISTS idx_application_events_app_user ON application_events (application_id, user_id, created_at ASC)",
    "CREATE INDEX IF NOT EXISTS idx_interviews_user_started ON interviews (user_id, started_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_interview_questions_iv_seq ON interview_questions (interview_id, sequence_number ASC)",
    "CREATE INDEX IF NOT EXISTS idx_interview_answers_iv ON interview_answers (interview_id, created_at ASC)",
    "CREATE INDEX IF NOT EXISTS idx_interview_answers_question_id ON interview_answers (question_id)",
    "CREATE INDEX IF NOT EXISTS idx_notification_logs_user_created ON notification_logs (user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_demo_sessions_expires_at ON demo_sessions (expires_at)",
    "CREATE INDEX IF NOT EXISTS idx_usage_metrics_op_mode ON usage_metrics (operation, ai_mode)",
)
