"""
LLM Service with provider abstraction (Gemini API, local Ollama, and deterministic fallback).

Key design points from PRD Section 13.3, 14.3, and 18.1:
- Timeout & bounded retries on external API calls.
- Pydantic validation of structured JSON responses.
- Usage metrics tracking (`usage_metrics` table).
- Graceful fallback when API keys are absent or quotas are exhausted, explicitly
  reporting `ai_mode = "fallback_sample"` vs `"live_llm"`.
"""

import json
import logging
import re
from typing import TypeVar
import uuid

import httpx
from pydantic import BaseModel, ValidationError

from backend.core.config import get_settings
from backend.database.db import get_conn, utc_now_iso

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _record_usage(
    actor_type: str,
    actor_id: str,
    operation: str,
    ai_mode: str,
    tokens_estimated: int = 0,
    success: bool = True,
    error_message: str = "",
) -> None:
    try:
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO usage_metrics (
                    id, actor_type, actor_id, operation, ai_mode,
                    tokens_estimated, success, error_message, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    actor_type,
                    actor_id,
                    operation,
                    ai_mode,
                    tokens_estimated,
                    1 if success else 0,
                    error_message[:300],
                    utc_now_iso(),
                ),
            )
    except Exception as exc:  # pragma: no cover - telemetry should never break requests
        logger.warning("Failed to record usage metric: %s", exc)


def _extract_json_block(raw_text: str) -> str:
    """Extract JSON payload from markdown code fences if present."""
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw_text)
    if fenced:
        return fenced.group(1).strip()
    start = raw_text.find("{")
    end = raw_text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return raw_text[start : end + 1]
    return raw_text.strip()


class LLMService:
    """Unified interface for calling Gemini, Ollama, or deterministic fallback."""

    def __init__(self, timeout_seconds: float = 20.0, max_retries: int = 2) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def is_live_configured(self) -> bool:
        settings = get_settings()
        provider = settings.LLM_PROVIDER.lower().strip()
        if provider == "gemini":
            return bool(settings.GEMINI_API_KEY.strip())
        if provider == "ollama":
            return bool(settings.OLLAMA_BASE_URL.strip())
        return False

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        operation: str,
        actor_type: str = "user",
        actor_id: str = "system",
    ) -> tuple[T | None, str]:
        """
        Attempt to generate a structured Pydantic object from the configured LLM.
        Returns (model_instance_or_None, ai_mode) where ai_mode is "live_llm" or "fallback_sample".
        If live provider is unconfigured, fails, or exhausts retries, returns (None, "fallback_sample").
        """
        settings = get_settings()
        provider = settings.LLM_PROVIDER.lower().strip()

        if provider == "fallback" or not self.is_live_configured():
            _record_usage(actor_type, actor_id, operation, "fallback_sample", 0, True)
            return None, "fallback_sample"

        last_err = ""
        for attempt in range(self.max_retries + 1):
            try:
                if provider == "gemini":
                    raw_text = self._call_gemini(system_prompt, user_prompt)
                elif provider == "ollama":
                    raw_text = self._call_ollama(system_prompt, user_prompt)
                else:
                    return None, "fallback_sample"

                json_str = _extract_json_block(raw_text)
                parsed = json.loads(json_str)
                if "ai_mode" in response_model.model_fields:
                    parsed["ai_mode"] = "live_llm"
                validated = response_model.model_validate(parsed)
                est_tokens = max(1, (len(system_prompt) + len(user_prompt) + len(raw_text)) // 4)
                _record_usage(actor_type, actor_id, operation, "live_llm", est_tokens, True)
                return validated, "live_llm"
            except (httpx.HTTPError, json.JSONDecodeError, ValidationError, KeyError, ValueError) as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                logger.warning("LLM attempt %s failed for %s: %s", attempt + 1, operation, last_err)

        _record_usage(actor_type, actor_id, operation, "fallback_sample", 0, False, last_err)
        return None, "fallback_sample"

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        settings = get_settings()
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.GEMINI_MODEL}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
        headers = {"x-goog-api-key": settings.GEMINI_API_KEY}
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_ollama(self, system_prompt: str, user_prompt: str) -> str:
        settings = get_settings()
        url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
        payload = {
            "model": settings.OLLAMA_MODEL,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return data["message"]["content"]


llm_service = LLMService()
