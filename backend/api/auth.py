"""Authentication endpoints: sign up, login, password reset, logout, and /api/me."""

from datetime import datetime, timedelta, timezone
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.deps import get_current_user
from backend.core.config import get_settings
from backend.core.security import create_access_token, hash_password, verify_password
from backend.database.db import dumps_json, get_conn, parse_utc_datetime, utc_now_iso
from backend.schemas.models import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    SignUpRequest,
)
from backend.services.email_service import email_service

router = APIRouter(tags=["Authentication"])


@router.post("/api/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignUpRequest):
    email_norm = payload.email.lower().strip()
    user_id = str(uuid.uuid4())
    now = utc_now_iso()
    pw_hash = hash_password(payload.password)

    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email_norm,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at)
            VALUES (?, ?, ?, ?, 'user', TRUE, ?)
            """,
            (user_id, email_norm, pw_hash, payload.full_name.strip(), now),
        )
        conn.execute(
            """
            INSERT INTO profiles (
                id, full_name, email, preferences, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                payload.full_name.strip(),
                email_norm,
                dumps_json({"preferred_titles": [], "preferred_locations": [], "work_mode": "any", "experience_level": "entry"}),
                now,
                now,
            ),
        )

    token = create_access_token(user_id=user_id, email=email_norm, role="user")
    return AuthResponse(
        access_token=token,
        user_id=user_id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        role="user",
    )


@router.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest):
    email_norm = payload.email.lower().strip()
    with get_conn() as conn:
        user = conn.execute(
            "SELECT id, email, password_hash, full_name, role, is_active FROM users WHERE email = ?",
            (email_norm,),
        ).fetchone()

    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is currently disabled.",
        )

    token = create_access_token(user_id=user["id"], email=user["email"], role=user["role"])
    return AuthResponse(
        access_token=token,
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        role=user["role"],
    )


@router.post("/api/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    email_norm = payload.email.lower().strip()
    settings = get_settings()
    dev_token: str | None = None

    user_row_id: str | None = None
    user_full_name = ""
    user_email = ""
    reset_token: str | None = None

    with get_conn() as conn:
        user = conn.execute(
            "SELECT id, full_name, email FROM users WHERE email = ?",
            (email_norm,),
        ).fetchone()

        if user:
            reset_token = secrets.token_urlsafe(24)
            expires = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
            conn.execute(
                """
                INSERT INTO password_reset_tokens (token, user_id, expires_at, used, created_at)
                VALUES (?, ?, ?, FALSE, ?)
                """,
                (reset_token, user["id"], expires, utc_now_iso()),
            )
            user_row_id = user["id"]
            user_full_name = user["full_name"]
            user_email = user["email"]

    if user_row_id and reset_token:
        email_service.send_notification(
            user_id=user_row_id,
            to_email=user_email,
            event_key=f"pw_reset:{reset_token}",
            event_type="password_reset",
            subject="JobMate AI — Password Reset Request",
            body=(
                f"Hi {user_full_name},\n\n"
                f"Use this reset token within 30 minutes: {reset_token}\n"
                f"Reset page: {settings.FRONTEND_URL}/reset-password?token={reset_token}"
            ),
        )
        if settings.APP_ENV == "development" and settings.EMAIL_PROVIDER == "console":
            dev_token = reset_token

    resp = {
        "message": "If an account exists for that email, password reset instructions have been sent."
    }
    if dev_token:
        resp["dev_reset_token"] = dev_token
    return resp


@router.post("/api/auth/reset-password")
def reset_password(payload: ResetPasswordRequest):
    now = datetime.now(timezone.utc)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM password_reset_tokens WHERE token = ?",
            (payload.token,),
        ).fetchone()
        if not row or row["used"]:
            raise HTTPException(status_code=400, detail="Invalid or already-used reset token.")
        expires_at = parse_utc_datetime(row["expires_at"])
        if expires_at is None or expires_at < now:
            raise HTTPException(status_code=400, detail="Reset token has expired.")

        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(payload.new_password), row["user_id"]),
        )
        conn.execute(
            "UPDATE password_reset_tokens SET used = TRUE WHERE token = ?",
            (payload.token,),
        )
    return {"message": "Password updated successfully. You can now log in."}


@router.post("/api/auth/logout")
def logout(current_user: dict = Depends(get_current_user)):
    # Stateless JWT logout: client discards token; endpoint confirms session closure.
    return {"message": "Logged out successfully.", "user_id": current_user["id"]}


@router.get("/api/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return current_user
