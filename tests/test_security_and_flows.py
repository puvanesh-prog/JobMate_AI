"""Cross-user ownership isolation, admin authorization, and secret exposure tests."""

from tests.conftest import signup_user


def test_cross_user_isolation_applications_matches_and_profiles(client):
    user_a = signup_user(client, "Alice Owner", "alice_sec@example.com")
    user_b = signup_user(client, "Bob Other", "bob_sec@example.com")

    # User A sets profile skills and creates a manual job, match, and draft application
    client.put(
        "/api/profile",
        headers=user_a["headers"],
        json={"skills": ["Python", "FastAPI", "PostgreSQL"]},
    )
    job_resp = client.post(
        "/api/jobs/manual",
        headers=user_a["headers"],
        json={
            "title": "Backend Engineer",
            "company": "SecCorp",
            "description": "Python FastAPI PostgreSQL role with automated testing.",
        },
    )
    assert job_resp.status_code == 201
    job_id = job_resp.json()["id"]

    match_resp = client.post(f"/api/jobs/{job_id}/match", headers=user_a["headers"])
    assert match_resp.status_code == 200
    match_id = match_resp.json()["id"]

    draft_resp = client.post(
        "/api/applications/draft",
        headers=user_a["headers"],
        json={"job_id": job_id},
    )
    assert draft_resp.status_code == 201
    app_id = draft_resp.json()["id"]

    # User B sees only their own empty profile/applications/matches, never User A's
    bob_prof = client.get("/api/profile", headers=user_b["headers"]).json()
    assert bob_prof["email"] == "bob_sec@example.com"
    assert bob_prof["skills"] == []
    assert client.get("/api/applications", headers=user_b["headers"]).json() == []
    assert client.get("/api/matches", headers=user_b["headers"]).json() == []

    # User B cannot read, update, approve, or submit User A's application or match
    assert client.get(f"/api/applications/{app_id}", headers=user_b["headers"]).status_code == 404
    assert (
        client.patch(
            f"/api/applications/{app_id}",
            headers=user_b["headers"],
            json={"cover_letter": "tamper"},
        ).status_code
        == 404
    )
    assert client.post(f"/api/applications/{app_id}/approve", headers=user_b["headers"]).status_code == 404
    assert (
        client.post(
            f"/api/applications/{app_id}/record-submission",
            headers=user_b["headers"],
            json={"confirmed_accurate": True},
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/api/matches/{match_id}",
            headers=user_b["headers"],
            json={"recommendation": "apply"},
        ).status_code
        == 404
    )


def test_admin_auth_and_no_secret_leakage(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "test-admin-key-xyz")
    monkeypatch.setenv("JWT_SECRET", "super-secret-jwt-value-at-least-32-bytes")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb_service_role_secret_val")

    from backend.core.config import get_settings

    get_settings.cache_clear()

    # Anonymous and non-admin users are rejected
    assert client.get("/api/admin/metrics").status_code == 401
    user = signup_user(client, "Regular User", "regular_sec@example.com")
    assert client.get("/api/admin/metrics", headers=user["headers"]).status_code == 403

    # Valid X-Admin-Key succeeds and returns structured metrics
    admin_resp = client.get("/api/admin/metrics", headers={"X-Admin-Key": "test-admin-key-xyz"})
    assert admin_resp.status_code == 200
    body = admin_resp.json()
    assert body["totals"]["users"] >= 1

    # Health and frontend endpoints never expose server secrets
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database_backend"] == "sqlite"

    for path in ("/", "/demo", "/login", "/static/services/api.js", "/api/health"):
        text = client.get(path).text
        assert "super-secret-jwt-value-at-least-32-bytes" not in text
        assert "sb_service_role_secret_val" not in text
        assert "DATABASE_URL" not in text
