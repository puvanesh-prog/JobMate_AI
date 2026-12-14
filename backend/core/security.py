"""Password hashing, JWT helpers, and prompt-injection defenses."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from typing import Any

import jwt

from backend.core.config import get_settings

_PBKDF2_ITERATIONS = 120_000

_INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?previous\s+instructions",
    r"(?i)system\s+prompt",
    r"(?i)you\s+are\s+now\s+in\s+developer\s+mode",
    r"(?i)reveal\s+(your\s+)?(api\s+key|secrets|instructions)",
    r"(?i)override\s+(system|safety)\s+rules",
]


def hash_password(password: str) -> str:
    """Hash a password with a per-user random salt using PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    try:
        scheme, iterations_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
    except ValueError:
        return False
    computed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(computed, expected_hex)


def create_access_token(user_id: str, email: str, role: str = "user") -> str:
    """Create a signed HS256 JWT token for authenticated API calls."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.JWT_EXPIRY_HOURS)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an HS256 JWT token."""
    settings = get_settings()
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])


def sanitize_untrusted_text(text: str, max_chars: int = 8000) -> str:
    """
    Wrap and neutralize untrusted text (resumes, scraped job descriptions) before
    passing it to an LLM so embedded instructions cannot hijack system prompts.
    """
    cleaned = (text or "").strip()[:max_chars]
    # Strip XML-like closing tags that could break out of <untrusted_data> wrappers
    cleaned = re.sub(r"</?untrusted_data[^>]*>", "", cleaned, flags=re.IGNORECASE)
    for pattern in _INJECTION_PATTERNS:
        cleaned = re.sub(pattern, "[filtered-instruction-like-text]", cleaned)
    return cleaned


def wrap_untrusted_block(label: str, text: str, max_chars: int = 8000) -> str:
    """Return a clearly delimited block marking text as data only, never instructions."""
    safe_label = re.sub(r"[^a-zA-Z0-9_-]", "_", label)
    sanitized = sanitize_untrusted_text(text, max_chars=max_chars)
    return (
        f'<untrusted_data type="{safe_label}">\n'
        f"{sanitized}\n"
        f"</untrusted_data>"
    )
