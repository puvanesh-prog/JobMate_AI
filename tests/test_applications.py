"""Application draft approval gate, daily submission limits, and notifications tests."""

from tests.conftest import signup_user


def test_application_approval_gate_and_daily_limit(client):
    user = signup_user(client, "Dev Patel", "dev@example.com")
    client.put(
        "/api/profile",
        headers=user["headers"],
        json={
            "skills": ["Python", "FastAPI"],
            "projects": [{"name": "API Helper", "description": "Python FastAPI service", "technologies": ["Python"]}],
        },
    )

    jobs = client.get("/api/jobs", headers=user["headers"]).json()
    assert len(jobs) >= 3

    # Create 4 drafts (DAILY_APPLICATION_LIMIT=3 in conftest)
    app_ids = []
    for idx in range(4):
        draft = client.post(
            "/api/applications/draft",
            headers=user["headers"],
            json={"job_id": jobs[idx % len(jobs)]["id"]},
        )
        assert draft.status_code == 201
        app_ids.append(draft.json()["id"])

    # Cannot mark Applied or record submission without explicit approval
    unapproved = client.post(
        f"/api/applications/{app_ids[0]}/record-submission",
        headers=user["headers"],
        json={"confirmed_accurate": True},
    )
    assert unapproved.status_code == 400

    patch_applied = client.patch(
        f"/api/applications/{app_ids[0]}",
        headers=user["headers"],
        json={"status": "Applied"},
    )
    assert patch_applied.status_code == 400

    # Approve and record up to daily limit (3)
    for aid in app_ids[:3]:
        ap = client.post(f"/api/applications/{aid}/approve", headers=user["headers"])
        assert ap.status_code == 200
        assert ap.json()["status"] == "Ready for review"

        sub = client.post(
            f"/api/applications/{aid}/record-submission",
            headers=user["headers"],
            json={"confirmed_accurate": True, "external_reference": "EXT-123"},
        )
        assert sub.status_code == 200
        assert sub.json()["status"] == "Applied"

    # 4th submission within 24h blocked by daily limit
    client.post(f"/api/applications/{app_ids[3]}/approve", headers=user["headers"])
    over = client.post(
        f"/api/applications/{app_ids[3]}/record-submission",
        headers=user["headers"],
        json={"confirmed_accurate": True},
    )
    assert over.status_code == 429

    # Notifications logged
    notifs = client.get("/api/notifications", headers=user["headers"]).json()
    assert len(notifs) >= 4
