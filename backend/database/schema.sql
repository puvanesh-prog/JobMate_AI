-- JobMate AI PostgreSQL / Supabase Schema with Row Level Security (RLS)
-- Compatible with Supabase Auth (auth.users) and PostgreSQL 15+

create extension if not exists "pgcrypto";

-- 1. Candidate Profiles
create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    full_name text not null,
    email text not null,
    phone text default '',
    location text default '',
    summary text default '',
    education jsonb not null default '[]'::jsonb,
    skills jsonb not null default '[]'::jsonb,
    projects jsonb not null default '[]'::jsonb,
    certifications jsonb not null default '[]'::jsonb,
    experience jsonb not null default '[]'::jsonb,
    preferences jsonb not null default '{}'::jsonb,
    confirmed_fields jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 2. Uploaded Resumes (files stored in private Supabase Storage bucket)
create table if not exists public.resumes (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    file_path text not null,
    original_filename text not null,
    parsed_text text not null default '',
    parsed_data jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

-- 3. Discovered / Imported Jobs (shared catalog of permitted listings)
create table if not exists public.jobs (
    id uuid primary key default gen_random_uuid(),
    source text not null,
    external_id text not null,
    title text not null,
    company text not null,
    location text default 'Remote',
    work_mode text default 'remote',
    description text not null,
    job_url text not null default '',
    requirements jsonb not null default '{}'::jsonb,
    discovered_at timestamptz not null default now(),
    last_verified_at timestamptz not null default now(),
    unique(source, external_id)
);

-- 4. Resume-Job Matches
create table if not exists public.job_matches (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    job_id uuid not null references public.jobs(id) on delete cascade,
    score integer not null check (score >= 0 and score <= 100),
    matching_skills jsonb not null default '[]'::jsonb,
    missing_skills jsonb not null default '[]'::jsonb,
    weak_skills jsonb not null default '[]'::jsonb,
    relevant_projects jsonb not null default '[]'::jsonb,
    improvements jsonb not null default '[]'::jsonb,
    recommendation text not null default 'review',
    explanation text not null default '',
    ai_mode text not null default 'fallback_sample',
    created_at timestamptz not null default now()
);

-- 5. Job Applications
create table if not exists public.applications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    job_id uuid not null references public.jobs(id) on delete cascade,
    status text not null default 'Drafting',
    cover_letter text not null default '',
    short_message text not null default '',
    answers jsonb not null default '[]'::jsonb,
    project_highlights jsonb not null default '[]'::jsonb,
    tailoring_tips jsonb not null default '[]'::jsonb,
    approved_at timestamptz,
    submitted_at timestamptz,
    external_reference text default '',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 6. Application Events (audit timeline)
create table if not exists public.application_events (
    id uuid primary key default gen_random_uuid(),
    application_id uuid not null references public.applications(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    event_type text not null,
    details jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

-- 7. Mock Interviews
create table if not exists public.interviews (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    target_role text not null,
    experience_level text not null default 'entry',
    interview_type text not null default 'mixed',
    difficulty text not null default 'medium',
    question_count integer not null default 5,
    focus_topics jsonb not null default '[]'::jsonb,
    plan jsonb not null default '[]'::jsonb,
    status text not null default 'in_progress',
    overall_score numeric(4,2),
    report jsonb,
    started_at timestamptz not null default now(),
    completed_at timestamptz
);

-- 8. Interview Questions
create table if not exists public.interview_questions (
    id uuid primary key default gen_random_uuid(),
    interview_id uuid not null references public.interviews(id) on delete cascade,
    question_text text not null,
    topic text not null,
    sequence_number integer not null,
    is_followup boolean not null default false,
    created_at timestamptz not null default now()
);

-- 9. Interview Answers & Rubric Evaluations
create table if not exists public.interview_answers (
    id uuid primary key default gen_random_uuid(),
    question_id uuid not null references public.interview_questions(id) on delete cascade,
    interview_id uuid not null references public.interviews(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    answer_text text not null,
    scores jsonb not null default '{}'::jsonb,
    feedback jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

-- 10. Notification Logs (idempotent delivery log)
create table if not exists public.notification_logs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    event_key text not null unique,
    event_type text not null,
    channel text not null default 'email',
    subject text not null default '',
    body text not null default '',
    status text not null default 'pending',
    retry_count integer not null default 0,
    provider_reference text default '',
    sent_at timestamptz,
    created_at timestamptz not null default now()
);

-- 11. Public Demo Sessions (strictly isolated from auth users)
create table if not exists public.demo_sessions (
    id text primary key,
    email text,
    email_consent boolean not null default false,
    state jsonb not null default '{}'::jsonb,
    request_count integer not null default 0,
    expires_at timestamptz not null,
    created_at timestamptz not null default now()
);

-- 12. Scheduler Leases (prevent overlapping scheduled discovery runs)
create table if not exists public.scheduler_leases (
    job_name text primary key,
    locked_until timestamptz,
    last_success_at timestamptz,
    last_status text default 'idle'
);

-- ============================================================================
-- Row Level Security (RLS) Policies
-- ============================================================================
alter table public.profiles enable row level security;
alter table public.resumes enable row level security;
alter table public.job_matches enable row level security;
alter table public.applications enable row level security;
alter table public.application_events enable row level security;
alter table public.interviews enable row level security;
alter table public.interview_questions enable row level security;
alter table public.interview_answers enable row level security;
alter table public.notification_logs enable row level security;
alter table public.jobs enable row level security;

create policy "profiles_owner_all" on public.profiles
    for all using (auth.uid() = id) with check (auth.uid() = id);

create policy "resumes_owner_all" on public.resumes
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "jobs_authenticated_read" on public.jobs
    for select using (auth.role() = 'authenticated');

create policy "job_matches_owner_all" on public.job_matches
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "applications_owner_all" on public.applications
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "application_events_owner_all" on public.application_events
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "interviews_owner_all" on public.interviews
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "interview_questions_owner_read" on public.interview_questions
    for select using (
        exists (
            select 1 from public.interviews i
            where i.id = interview_questions.interview_id and i.user_id = auth.uid()
        )
    );

create policy "interview_answers_owner_all" on public.interview_answers
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "notification_logs_owner_read" on public.notification_logs
    for select using (auth.uid() = user_id);
