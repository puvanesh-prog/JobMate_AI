"""Authenticated AI Interviewer flow, rubric scoring, adaptive follow-up, and analytics tests."""

from tests.conftest import signup_user


def test_authenticated_interview_lifecycle_and_analytics(client):
    user = signup_user(client, "Ananya Rao", "ananya@example.com")
    client.put(
        "/api/profile",
        headers=user["headers"],
        json={
            "skills": ["Python", "FastAPI", "RAG", "Pytest"],
            "projects": [
                {
                    "name": "RAG Notes Assistant",
                    "description": "FastAPI + FAISS Q&A backend.",
                    "technologies": ["Python", "FastAPI", "FAISS"],
                }
            ],
        },
    )

    start = client.post(
        "/api/interviews",
        headers=user["headers"],
        json={
            "target_role": "Junior Generative AI Engineer",
            "interview_type": "mixed",
            "difficulty": "medium",
            "question_count": 2,
        },
    )
    assert start.status_code == 201
    iv_id = start.json()["id"]

    # Submit a short first answer (likely triggers adaptive follow-up)
    step = client.post(
        f"/api/interviews/{iv_id}/answer",
        headers=user["headers"],
        json={"answer_text": "I used FastAPI and FAISS in my project."},
    )
    assert step.status_code == 200
    assert "evaluate_answer" in step.json()["workflow_trace"]

    # Answer remaining questions until ready_to_complete
    safety_counter = 0
    current = step.json()
    while not current["ready_to_complete"] and safety_counter < 6:
        safety_counter += 1
        current = client.post(
            f"/api/interviews/{iv_id}/answer",
            headers=user["headers"],
            json={
                "question_id": current["next_question"]["id"],
                "answer_text": (
                    "First, we validate inputs and outputs using Pydantic schemas. "
                    "For example, in my RAG Notes Assistant API, I chunk documents, "
                    "enforce timeouts on external calls, and write Pytest mocks so failures degrade gracefully."
                ),
            },
        ).json()

    assert current["ready_to_complete"] is True

    # Complete and fetch report
    comp = client.post(f"/api/interviews/{iv_id}/complete", headers=user["headers"])
    assert comp.status_code == 200
    rep = comp.json()
    assert rep["questions_completed"] >= 2
    assert 1.0 <= rep["overall_score"] <= 5.0
    assert len(rep["category_scores"]) == 6

    fetched_rep = client.get(f"/api/interviews/{iv_id}/report", headers=user["headers"])
    assert fetched_rep.status_code == 200

    # Dashboard analytics reflects completed interview
    stats = client.get("/api/dashboard/analytics", headers=user["headers"]).json()
    assert stats["interviews_total"] == 1
    assert stats["recent_interview_score"] == rep["overall_score"]
