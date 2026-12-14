"""Public demo flow, session isolation, expiry, and quota tests."""

from datetime import datetime, timedelta, timezone

from backend.database.db import get_conn


def test_public_demo_full_journey(client):
    # Step A: Start session without authentication
    s = client.post("/api/demo/session", json={})
    assert s.status_code == 201
    data = s.json()
    session_id = data["session_id"]
    assert data["candidate"]["full_name"] == "Alex Developer"
    assert len(data["sample_jobs"]) >= 3
    sample_job_id = data["sample_jobs"][0]["id"]

    # Step B: Match
    m = client.post(
        "/api/demo/match",
        json={"session_id": session_id, "sample_job_id": sample_job_id},
    )
    assert m.status_code == 200
    m_data = m.json()
    assert 0 <= m_data["score"] <= 100
    assert m_data["ai_mode"] == "fallback_sample"

    # Step C: Application draft preview (cannot submit real application)
    d = client.post(
        "/api/demo/application-draft",
        json={"session_id": session_id, "sample_job_id": sample_job_id},
    )
    assert d.status_code == 200
    assert d.json()["can_submit_real_application"] is False
    assert "Alex Developer" in d.json()["cover_letter"]

    # Step D & E: 3-question mock interview -> final report
    iv = client.post(
        "/api/demo/interviews",
        json={"session_id": session_id, "target_role": "Junior Generative AI Engineer", "question_count": 3},
    )
    assert iv.status_code == 201
    iv_id = iv.json()["interview_id"]

    for idx in range(3):
        ans = client.post(
            f"/api/demo/interviews/{iv_id}/answer",
            json={
                "session_id": session_id,
                "answer_text": f"In my FastAPI and RAG project #{idx + 1}, I validate schemas with Pydantic and handle API timeouts.",
            },
        )
        assert ans.status_code == 200
        if idx < 2:
            assert ans.json()["completed"] is False
        else:
            assert ans.json()["completed"] is True
            assert ans.json()["report"]["questions_completed"] == 3

    rep = client.get(f"/api/demo/interviews/{iv_id}/report?session_id={session_id}")
    assert rep.status_code == 200
    assert rep.json()["overall_score"] >= 1.0


def test_demo_session_isolation_expiry_and_quota(client):
    s1 = client.post("/api/demo/session", json={}).json()["session_id"]
    s2 = client.post("/api/demo/session", json={}).json()["session_id"]

    # s1 starts an interview; s2 cannot access s1's interview
    iv = client.post(
        "/api/demo/interviews",
        json={"session_id": s1, "question_count": 3},
    ).json()["interview_id"]

    cross = client.get(f"/api/demo/interviews/{iv}/report?session_id={s2}")
    assert cross.status_code == 404

    # Quota limit enforced (DEMO_MAX_REQUESTS = 10 in conftest; 1 already used)
    for _ in range(9):
        ok = client.post("/api/demo/match", json={"session_id": s1, "sample_job_id": "sample-genai-1"})
        assert ok.status_code == 200
    over = client.post("/api/demo/match", json={"session_id": s1, "sample_job_id": "sample-genai-1"})
    assert over.status_code == 429

    # Expired session returns 410
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    with get_conn() as conn:
        conn.execute("UPDATE demo_sessions SET expires_at = ? WHERE id = ?", (past, s2))
    expired = client.get(f"/api/demo/session/{s2}")
    assert expired.status_code == 410
