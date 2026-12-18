from fastapi.testclient import TestClient


def test_refresh_token_rotation_reuse_revocation_email_verify_and_password_reset(
    client: TestClient,
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "hardened@example.com",
            "password": "InitialPassword123!",
            "full_name": "Hardened User",
        },
    )
    assert reg.status_code == 201
    # Verify OWASP security headers & correlation ID
    assert reg.headers["X-Content-Type-Options"] == "nosniff"
    assert reg.headers["X-Frame-Options"] == "DENY"
    assert "X-Request-ID" in reg.headers

    data = reg.json()
    access_1 = data["access_token"]
    refresh_1 = data["refresh_token"]
    verify_tok = data["verification_token_preview"]
    assert refresh_1 and verify_tok

    # Confirm email verification
    ver = client.post("/api/v1/auth/verify-email/confirm", json={"token": verify_tok})
    assert ver.status_code == 200
    assert ver.json()["email_verified"] is True

    # Rotate refresh token -> issues refresh_2 and revokes refresh_1
    rot = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot.status_code == 200
    refresh_2 = rot.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replaying already-used refresh_1 triggers reuse family revocation!
    replay_old = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay_old.status_code == 401
    replay_new = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert replay_new.status_code == 401

    # Password reset flow revokes sessions and updates credentials
    rst_req = client.post("/api/v1/auth/password-reset/request", json={"email": "hardened@example.com"})
    assert rst_req.status_code == 200
    reset_tok = rst_req.json()["dev_token"]
    assert reset_tok

    rst_ok = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_tok, "new_password": "UpdatedPassword456!"},
    )
    assert rst_ok.status_code == 200

    # Old password fails, new password succeeds
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "hardened@example.com", "password": "InitialPassword123!"},
        ).status_code
        == 401
    )
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "hardened@example.com", "password": "UpdatedPassword456!"},
    )
    assert new_login.status_code == 200

    # List active sessions & logout
    headers = {"Authorization": f"Bearer {access_1}"}
    sessions = client.get("/api/v1/auth/sessions", headers=headers)
    assert sessions.status_code == 200
    assert len(sessions.json()) >= 2
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204


def test_brute_force_login_lockout_and_malicious_code_security_guard(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "locktest@example.com",
            "password": "ValidPassword123!",
            "full_name": "Lock User",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Malicious Python socket/subprocess/eval attempts must be blocked pre-execution
    for malicious_py in [
        "import socket\ndef two_sum(nums, target): return [0, 1]\n",
        "import subprocess\ndef two_sum(nums, target): return [0, 1]\n",
        "def two_sum(nums, target):\n    return eval('[0, 1]')\n",
    ]:
        res = client.post(
            "/api/v1/submissions",
            headers=headers,
            json={
                "question_id": "two-sum",
                "language": "python",
                "mode": "run",
                "source_code": malicious_py,
            },
        )
        assert res.status_code == 201
        assert res.json()["execution_result"]["verdict"] == "SECURITY_VIOLATION"

    # Malicious JavaScript child_process attempt blocked
    malicious_js = 'const cp = require("child_process");\nfunction two_sum(nums, target) { return [0,1]; }\n'
    res_js = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={
            "question_id": "two-sum",
            "language": "javascript",
            "mode": "run",
            "source_code": malicious_js,
        },
    )
    assert res_js.status_code == 201
    assert res_js.json()["execution_result"]["verdict"] == "SECURITY_VIOLATION"

    # Brute-force failed logins trigger 429 temporary lockout
    for _ in range(6):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "locktest@example.com", "password": "bad-password"},
        )
        assert r.status_code == 401
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "locktest@example.com", "password": "ValidPassword123!"},
    )
    assert locked.status_code == 429
