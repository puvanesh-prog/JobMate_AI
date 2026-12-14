"""
Notification Service with idempotent event keys, delivery tracking, and bounded retries.

Supports:
- `console` (default local mode: logs & stores notifications in `notification_logs` so
  learners can inspect every outgoing email in the UI without needing SMTP keys)
- `smtp` (real SMTP email delivery)
- `resend` (Resend HTTP API)
"""

from email.message import EmailMessage
import logging
import smtplib
import uuid

import httpx

from backend.core.config import get_settings
from backend.database.db import get_conn, utc_now_iso

logger = logging.getLogger(__name__)


class EmailNotificationService:
    """Send and track email notifications without duplicate deliveries."""

    def send_notification(
        self,
        *,
        user_id: str,
        to_email: str,
        event_key: str,
        event_type: str,
        subject: str,
        body: str,
        max_retries: int = 2,
    ) -> dict:
        """
        Send a notification once per unique `event_key`.
        Respects user's `notification_prefs.email_enabled` flag when set.
        """
        with get_conn() as conn:
            existing = conn.execute(
                "SELECT id, status, sent_at FROM notification_logs WHERE event_key = ?",
                (event_key,),
            ).fetchone()
            if existing:
                return {
                    "id": existing["id"],
                    "status": existing["status"],
                    "deduplicated": True,
                }

            profile = conn.execute(
                "SELECT notification_prefs FROM profiles WHERE id = ?",
                (user_id,),
            ).fetchone()
            if profile:
                import json

                prefs = json.loads(profile["notification_prefs"] or "{}")
                if not prefs.get("email_enabled", True):
                    return {"id": None, "status": "skipped_unsubscribed", "deduplicated": False}

            notif_id = str(uuid.uuid4())
            now = utc_now_iso()
            conn.execute(
                """
                INSERT INTO notification_logs (
                    id, user_id, event_key, event_type, channel,
                    subject, body, status, retry_count, provider_reference, created_at
                ) VALUES (?, ?, ?, ?, 'email', ?, ?, 'pending', 0, '', ?)
                """,
                (notif_id, user_id, event_key, event_type, subject, body, now),
            )

        settings = get_settings()
        provider = settings.EMAIL_PROVIDER.lower().strip()
        status = "sent"
        provider_ref = ""
        retries = 0

        for attempt in range(max_retries + 1):
            try:
                if provider == "console" or not settings.EMAIL_FROM_ADDRESS:
                    provider_ref = f"console://{notif_id}"
                    logger.info("Simulated email to %s | %s", to_email, subject)
                    break
                elif provider == "smtp":
                    provider_ref = self._send_smtp(to_email, subject, body)
                    break
                elif provider == "resend":
                    provider_ref = self._send_resend(to_email, subject, body)
                    break
                else:
                    provider_ref = f"console://{notif_id}"
                    break
            except Exception as exc:
                retries = attempt + 1
                logger.warning("Email send attempt %s failed: %s", retries, exc)
                if attempt == max_retries:
                    status = "failed"

        with get_conn() as conn:
            conn.execute(
                """
                UPDATE notification_logs
                SET status = ?, retry_count = ?, provider_reference = ?, sent_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    retries,
                    provider_ref,
                    utc_now_iso() if status == "sent" else None,
                    notif_id,
                ),
            )

        return {"id": notif_id, "status": status, "deduplicated": False}

    def _send_smtp(self, to_email: str, subject: str, body: str) -> str:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM_ADDRESS
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return f"smtp://{settings.SMTP_HOST}"

    def _send_resend(self, to_email: str, subject: str, body: str) -> str:
        settings = get_settings()
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.EMAIL_API_KEY}"},
                json={
                    "from": settings.EMAIL_FROM_ADDRESS,
                    "to": [to_email],
                    "subject": subject,
                    "text": body,
                },
            )
            resp.raise_for_status()
            return resp.json().get("id", "resend")


email_service = EmailNotificationService()
