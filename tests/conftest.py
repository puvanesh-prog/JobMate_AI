"""Shared pytest fixtures configuring isolated temporary DB, storage, and TestClient."""

import pytest
from fastapi.testclient import TestClient

from backend.core.config import get_settings
from backend.core.rate_limit import rate_limiter
from backend.database.db import close_db_pool, init_db
from backend.main import app


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_jobmate.db"
    storage_dir = tmp_path / "resumes"
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("LLM_PROVIDER", "fallback")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("EMAIL_PROVIDER", "console")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("STORAGE_PATH", str(storage_dir))
    monkeypatch.setenv("DEMO_MAX_REQUESTS", "10")
    monkeypatch.setenv("DAILY_APPLICATION_LIMIT", "3")

    get_settings.cache_clear()
    rate_limiter.reset()
    init_db()
    yield
    close_db_pool()
    get_settings.cache_clear()
    rate_limiter.reset()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def signup_user(client: TestClient, name: str, email: str, password: str = "StrongPass123!") -> dict:
    resp = client.post(
        "/api/auth/signup",
        json={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"headers": {"Authorization": f"Bearer {data['access_token']}"}, **data}
