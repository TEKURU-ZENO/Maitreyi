from fastapi.testclient import TestClient

from app.core.security import create_access_token


def test_register_login_and_profile_update(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Candidate1@Example.com",
            "password": "StrongPassword123!",
            "full_name": "Maitreyi Tester",
            "target_role": "Backend",
            "experience_level": "Junior",
            "primary_language": "python",
        },
    )
    assert reg.status_code == 201, reg.text
    body = reg.json()
    token = body["access_token"]
    assert body["user"]["email"] == "candidate1@example.com"
    assert body["user"]["target_role"] == "Backend"

    # Duplicate email is rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "candidate1@example.com",
            "password": "StrongPassword123!",
            "full_name": "Duplicate",
        },
    )
    assert dup.status_code == 409

    # Login succeeds with normalized email
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "CANDIDATE1@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == body["user"]["id"]

    # Wrong password fails
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "candidate1@example.com", "password": "wrong"},
    )
    assert bad.status_code == 401

    headers = {"Authorization": f"Bearer {token}"}
    patch = client.patch(
        "/api/v1/candidates/me",
        headers=headers,
        json={
            "bio": "Preparing for backend systems & DSA interviews",
            "skills": [
                {"skill": "Hash Maps", "proficiency": 4},
                {"skill": "Dynamic Programming", "proficiency": 3},
            ],
        },
    )
    assert patch.status_code == 200
    prof = patch.json()
    assert prof["bio"] == "Preparing for backend systems & DSA interviews"
    assert len(prof["skills"]) == 2


def test_supabase_compatible_jwt_auto_provisioning(client: TestClient) -> None:
    external_token = create_access_token(
        subject="550e8400-e29b-41d4-a716-446655440000",
        email="supabase.user@example.com",
    )
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {external_token}"},
    )
    assert me.status_code == 200
    assert me.json()["id"] == "550e8400-e29b-41d4-a716-446655440000"
    assert me.json()["email"] == "supabase.user@example.com"
