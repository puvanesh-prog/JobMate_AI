"""Shared FastAPI dependencies for authentication, ownership, and rate limiting."""

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from backend.core.config import get_settings
from backend.core.rate_limit import rate_limiter
from backend.core.security import decode_access_token
from backend.database.db import get_conn, loads_json, to_iso_str

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """Validate Bearer JWT token and load active user from database."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload.")

    with get_conn() as conn:
        user = conn.execute(
            "SELECT id, email, full_name, role, is_active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not user or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or disabled.",
        )
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
    }


def require_admin(
    request: Request,
    x_admin_key: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """Allow access only to admin-role JWT users or valid server-side X-Admin-Key."""
    settings = get_settings()
    if settings.ADMIN_API_KEY and x_admin_key and x_admin_key == settings.ADMIN_API_KEY:
        return {"id": "admin-key", "role": "admin"}
    user = get_current_user(credentials)
    if user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")
    return user


def enforce_ai_rate_limit(request: Request, key_prefix: str, max_requests: int = 30, window_seconds: int = 60) -> None:
    """Apply sliding-window rate limit keyed by client IP + prefix."""
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = rate_limiter.allow(
        f"{key_prefix}:{client_ip}",
        max_requests=max_requests,
        window_seconds=window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )


def load_candidate_profile(user_id: str) -> dict:
    """Load owner-scoped candidate profile dictionary."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone()
        latest_resume = conn.execute(
            "SELECT parsed_text FROM resumes WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Candidate profile not found.")
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "location": row["location"],
        "summary": row["summary"],
        "education": loads_json(row["education"], []),
        "skills": loads_json(row["skills"], []),
        "projects": loads_json(row["projects"], []),
        "certifications": loads_json(row["certifications"], []),
        "experience": loads_json(row["experience"], []),
        "preferences": loads_json(row["preferences"], {}),
        "confirmed_fields": loads_json(row["confirmed_fields"], []),
        "notification_prefs": loads_json(row["notification_prefs"], {}),
        "latest_resume_text": latest_resume["parsed_text"] if latest_resume else "",
        "created_at": to_iso_str(row["created_at"]),
        "updated_at": to_iso_str(row["updated_at"]),
    }
