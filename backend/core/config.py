"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Typed runtime settings with safe local defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:8000"

    JWT_SECRET: str = "dev-only-insecure-secret-change-in-production"
    JWT_EXPIRY_HOURS: int = 24

    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    DATABASE_URL: str = ""
    EMAIL_PROVIDER: str = "console"
    EMAIL_API_KEY: str = ""
    EMAIL_FROM_ADDRESS: str = "noreply@jobmate.local"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""

    DEMO_ENABLED: bool = True
    DEMO_MAX_REQUESTS: int = 15
    DEMO_SESSION_TTL_MINUTES: int = 60

    JOB_DISCOVERY_ENABLED: bool = True
    JOB_DISCOVERY_INTERVAL_MINUTES: int = 45
    DAILY_APPLICATION_LIMIT: int = 15
    MAX_DAILY_APPLICATION_LIMIT: int = 20

    ADMIN_API_KEY: str = ""
    LOG_LEVEL: str = "INFO"

    DATABASE_PATH: str = str(BASE_DIR / "backend" / "database" / "local.db")
    STORAGE_PATH: str = str(BASE_DIR / "backend" / "storage" / "resumes")

    @field_validator("DAILY_APPLICATION_LIMIT")
    @classmethod
    def clamp_daily_limit(cls, value: int, info) -> int:
        hard_cap = 20
        if value < 1:
            return 1
        return min(value, hard_cap)

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.SUPABASE_URL.strip() and self.SUPABASE_ANON_KEY.strip())

    @property
    def effective_daily_limit(self) -> int:
        return min(self.DAILY_APPLICATION_LIMIT, self.MAX_DAILY_APPLICATION_LIMIT)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
