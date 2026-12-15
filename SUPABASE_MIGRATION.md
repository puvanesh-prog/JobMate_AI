# JobMate AI — Supabase PostgreSQL Migration Guide

This guide covers migrating **JobMate AI** from local SQLite to **Supabase PostgreSQL** (via **Psycopg 3**) while keeping local SQLite as a zero-setup fallback when `DATABASE_URL` is unset.

---

## 1. Required Software

- **Python** 3.11+ (3.12 recommended; matching `.github/workflows/job_discovery.yml`)
- **Virtual environment** (`.venv`) with dependencies from `requirements.txt` (`psycopg[binary]>=3.2.0`)
- **Supabase account & project** (PostgreSQL 15+)
- **Git** (on branch `supabase-postgres`)
- Optional: **Render** account for deployment

---

## 2. Environment Setup

Create and activate the virtual environment, then install dependencies:

```powershell
cd e:\JobMate_AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` (`.env` is gitignored — **never commit real credentials**):

```powershell
Copy-Item .env.example .env
```

---

## 3. Supabase Project Setup

1. Sign in to [Supabase](https://supabase.com/) and create a new project (or open your existing JobMate AI project).
2. Wait for database provisioning to complete and record your database password safely.
3. **Important Authentication Note:** JobMate AI uses its own custom FastAPI authentication (`public.users` + PBKDF2-HMAC-SHA256 password hashes + HS256 JWTs), **not** Supabase Auth (`auth.users`). Do not point foreign keys at `auth.users`.

---

## 4. Obtaining the Supabase Connection String

In the Supabase Dashboard:

1. Click **Connect** (top toolbar) or navigate to **Project Settings → Database → Connection string**.
2. Select **URI** and choose **Session pooler** (port `5432`, IPv4-compatible, suitable for Render and persistent FastAPI servers).
   - Example format:
     ```text
     postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
     ```
3. Append `?sslmode=require` at the end of the URI.

---

## 5. Configuring `DATABASE_URL`

Set `DATABASE_URL` in `.env` (or Render environment variables):

```env
APP_ENV=development
APP_BASE_URL=http://localhost:8000
FRONTEND_URL=http://localhost:8000

JWT_SECRET=replace-with-a-long-random-secret
LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash

# Leave empty for local SQLite fallback; set to Supabase Session Pooler URI for PostgreSQL
DATABASE_URL=postgresql://postgres.<project-ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
DATABASE_CONNECT_TIMEOUT=15

# Optional Supabase API metadata (never expose service-role key to frontend)
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
```

### URL-Encoding Special Characters in Passwords

If your database password contains special characters, URL-encode them before placing the password in `DATABASE_URL` (e.g., `@` → `%40`, `#` → `%23`, `/` → `%2F`, `?` → `%3F`, `%` → `%25`, `:` → `%3A`):

```powershell
python -c "from urllib.parse import quote_plus; print(quote_plus('your-password-here'))"
```

> **Security Reminder:** Never hardcode secrets, commit `.env`, or log `DATABASE_URL`. `backend/core/config.py` validates `DATABASE_URL` format and `RequestContextFilter` redacts connection string credentials in logs.

---

## 6. Executing the PostgreSQL Schema

You can initialize tables in either of two ways:

### Option A — Supabase SQL Editor (Recommended for full RLS policies)

1. Open **Supabase Dashboard → SQL Editor → New query**.
2. Copy the full contents of `backend/database/schema.sql` and run it.
3. Verify all 15 tables (`users`, `password_reset_tokens`, `profiles`, `resumes`, `jobs`, `job_matches`, `applications`, `application_events`, `interviews`, `interview_questions`, `interview_answers`, `notification_logs`, `demo_sessions`, `scheduler_leases`, `usage_metrics`), indexes, and RLS policies were created cleanly.
4. `schema.sql` is idempotent (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, `DROP POLICY IF EXISTS` + `CREATE POLICY`).

### Option B — Automatic Application Startup (`init_db()`)

When `DATABASE_URL` is configured, starting FastAPI runs `init_db()` on startup, which executes `POSTGRES_CORE_DDL_STATEMENTS` (`CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`). Still run `backend/database/schema.sql` in Supabase SQL Editor to ensure **Row Level Security (RLS)** is enabled on all public tables.

### Security & RLS Model

- The FastAPI backend connects via `DATABASE_URL` (the privileged PostgreSQL pooler role) and enforces strict `user_id` filtering on every user-owned endpoint (`profiles`, `resumes`, `job_matches`, `applications`, `application_events`, `interviews`, `interview_questions`, `interview_answers`, `notification_logs`).
- Enabling RLS alone does **not** restrict a privileged `postgres` connection; instead, RLS in `schema.sql` acts as **defense-in-depth** to block unauthenticated or unauthorized access via Supabase's public PostgREST Data API (`SUPABASE_ANON_KEY`), keeping `users`, `password_reset_tokens`, `demo_sessions`, `scheduler_leases`, and `usage_metrics` completely inaccessible via PostgREST.

---

## 7. Starting the Application Locally

### With Local SQLite Fallback (`DATABASE_URL` empty)

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```

### With Supabase PostgreSQL (`DATABASE_URL` set in `.env`)

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```

Verify active database backend at `http://localhost:8000/api/health` (`"database_backend": "postgresql"` or `"sqlite"`).

---

## 8. Running Tests

### Default Test Suite (SQLite + Mocked PostgreSQL Compatibility Tests)

`tests/conftest.py` forces `DATABASE_URL=""` for the isolated fixture so unit tests never accidentally mutate a live Supabase database:

```powershell
.\.venv\Scripts\pytest.exe -q
```

### Live PostgreSQL Integration Test

To verify against a dedicated **test** PostgreSQL / Supabase database (never point `TEST_DATABASE_URL` at production data):

```powershell
$env:TEST_DATABASE_URL="postgresql://postgres.<project-ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require"
.\.venv\Scripts\pytest.exe -q
Remove-Item Env:\TEST_DATABASE_URL
```

---

## 9. Migrating Existing SQLite Data

If you have an existing local SQLite database (e.g., `backend/database/local.db`):

1. **Back up the SQLite file first:**
   ```powershell
   Copy-Item backend\database\local.db backend\database\local.db.backup
   ```
2. **Dry-run** to inspect row counts without writing to PostgreSQL:
   ```powershell
   .\.venv\Scripts\python.exe -m backend.database.migrate_sqlite_to_postgres --dry-run
   ```
3. **Run the migration** inside a single transaction (non-destructive, preserves IDs, relationships, password hashes, timestamps, and JSON fields, and skips duplicates safely via `ON CONFLICT DO NOTHING`):
   ```powershell
   .\.venv\Scripts\python.exe -m backend.database.migrate_sqlite_to_postgres
   ```

The original SQLite file is opened read-only and never modified or deleted.

---

## 10. Configuring Render & Scheduled Discovery

### Render Web Service Environment Variables

Set these in **Render Dashboard → Environment**:

- `APP_ENV=production`
- `APP_BASE_URL=https://<your-render-service>.onrender.com`
- `FRONTEND_URL=https://<your-render-service>.onrender.com`
- `JWT_SECRET=<strong-random-64-char-secret>`
- `DATABASE_URL=<supabase-session-pooler-uri-with-sslmode=require>`
- `DATABASE_CONNECT_TIMEOUT=15`
- `LLM_PROVIDER=gemini`
- `GEMINI_API_KEY=<your-gemini-key>`
- `GEMINI_MODEL=gemini-2.5-flash`
- `ADMIN_API_KEY=<strong-random-admin-key>`
- Optional email settings (`EMAIL_PROVIDER`, `EMAIL_API_KEY` or `SMTP_*`)

**Start Command on Render:**

```bash
uvicorn backend.main:app --host 0.0.0.0 --port $PORT
```

### GitHub Actions Scheduled Discovery

`.github/workflows/job_discovery.yml` uses `DATABASE_URL`. Add `DATABASE_URL` to **GitHub Repository Settings → Secrets and variables → Actions** so scheduled discovery runs write to Supabase PostgreSQL instead of an ephemeral runner SQLite file.

---

## 11. Backup and Rollback Instructions

### Backups

- **Before migrating or running schema changes:**
  - Copy any local `backend/database/local.db` to `local.db.backup`.
  - In Supabase Dashboard → **Database → Backups**, verify automated daily backups or take a manual snapshot / `pg_dump` before major changes:
    ```bash
    pg_dump "$DATABASE_URL" --format=custom --no-owner --file=jobmate_backup.dump
    ```

### Rollback Procedure

1. **Immediate Runtime Rollback to SQLite (Local / Emergency):**
   - Clear `DATABASE_URL` (`DATABASE_URL=`) and restart the server; the app falls back to SQLite automatically.
2. **Database Restore (Supabase):**
   - Restore from Supabase Point-in-Time Recovery / automated backup in **Database → Backups**, or restore a `pg_dump` archive into a clean database with `pg_restore`.
3. **Code Rollback:**
   - Revert to the previous commit or `main` branch (`git checkout main`), keeping the intact `local.db.backup`.

---

## 12. Known Limitations & Separate Resume Storage Design (Phase 9)

1. **Resume File Persistence on Render (Out of Scope for DB Migration):**
   - Migrating the database to Supabase PostgreSQL makes user accounts, profiles, resume *metadata/parsed text*, jobs, applications, and interviews persistent.
   - However, uploaded resume binaries (`.pdf`, `.docx`, `.txt`) are still written to `STORAGE_PATH` (`backend/storage/resumes/<user_id>/`), which is **ephemeral on Render's default filesystem** and lost on redeploy or instance restart.
   - **Recommended Next Step (Private Supabase Storage Migration):**
     - Create a **private** Supabase Storage bucket (e.g., `resumes`) with no public URLs.
     - Upload resume bytes from the FastAPI backend using `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` (server-side only; never sent to the browser) to `<user_id>/<uuid>_<filename>`.
     - Store the bucket object key in `resumes.file_path` and generate short-lived signed URLs or stream downloads only after verifying `user_id` ownership in FastAPI.
2. **In-Memory Rate Limiter:**
   - `backend/core/rate_limit.py` uses an in-memory per-process sliding window, which resets on restart and is per-worker.
3. **Connection Pool Sizing:**
   - `backend/database/db.py` maintains an in-process pool (`max_size=8` per worker) over Supabase's Session Pooler. Keep Render worker count aligned with your Supabase Session Pooler connection limits.
