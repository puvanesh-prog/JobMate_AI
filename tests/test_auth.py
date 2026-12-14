"""Authentication, password reset, and cross-user isolation security tests."""

from tests.conftest import signup_user


def test_landing_and_public_pages_accessible(client):
    for route in ("/", "/demo", "/login", "/signup", "/forgot-password"):
        resp = client.get(route)
        assert resp.status_code == 200


def test_signup_login_password_reset_and_logout(client):
    user = signup_user(client, "Priya Sharma", "priya@example.com", "SecretPass123!")
    assert user["email"] == "priya@example.com"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Priya 2",
            "email": "priya@example.com",
            "password": "SecretPass123!",
            "confirm_password": "SecretPass123!",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Forgot & reset password
    fp = client.post("/api/auth/forgot-password", json={"email": "priya@example.com"})
    assert fp.status_code == 200
    reset_token = fp.json()["dev_reset_token"]

    rp = client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "NewStrongPass456!",
            "confirm_password": "NewStrongPass456!",
        },
    )
    assert rp.status_code == 200

    # Login with new password works
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "NewStrongPass456!"},
    )
    assert ok_login.status_code == 200

    # Logout works
    lo = client.post("/api/auth/logout", headers=user["headers"])
    assert lo.status_code == 200


def test_anonymous_cannot_access_private_endpoints(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/jobs").status_code == 401
    assert client.get("/api/applications").status_code == 401
    assert client.get("/api/interviews").status_code == 401


def test_cross_user_isolation(client):
    user_a = signup_user(client, "User A", "usera@example.com")
    user_b = signup_user(client, "User B", "userb@example.com")

    # User A uploads a resume and starts an interview
    res_up = client.post(
        "/api/resumes",
        headers=user_a["headers"],
        files={"file": ("a_resume.txt", b"Skills: Python, FastAPI, RAG", "text/plain")},
    )
    assert res_up.status_code == 201
    resume_id = res_up.json()["id"]

    iv = client.post(
        "/api/interviews",
        headers=user_a["headers"],
        json={"target_role": "Junior GenAI Engineer", "question_count": 2},
    )
    assert iv.status_code == 201
    iv_id = iv.json()["id"]

    # User B cannot read or delete User A's resume or interview
    assert client.delete(f"/api/resumes/{resume_id}", headers=user_b["headers"]).status_code == 404
    assert client.get(f"/api/interviews/{iv_id}", headers=user_b["headers"]).status_code == 404
    assert client.get("/api/resumes", headers=user_b["headers"]).json() == []
