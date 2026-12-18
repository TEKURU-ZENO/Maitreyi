from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password1234!",
            "full_name": "Candidate User",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_question_bank_hides_hidden_tests_and_reference_solutions(client: TestClient) -> None:
    headers = _auth_headers(client, "qtester@example.com")
    listing = client.get("/api/v1/questions", headers=headers)
    assert listing.status_code == 200
    questions = listing.json()
    assert len(questions) >= 3
    slugs = {q["slug"] for q in questions}
    assert {"two-sum", "valid-parentheses", "maximum-subarray"}.issubset(slugs)

    detail_resp = client.get("/api/v1/questions/two-sum", headers=headers)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["code"] == "DSA-001"
    assert len(detail["public_test_cases"]) == 3
    # Ensure hidden tests and reference solutions are never serialized to client
    assert "reference_solutions" not in detail
    assert "test_cases" not in detail
    for tc in detail["public_test_cases"]:
        assert tc["input_data"]["nums"] != [-10, -1, -18, -19]


def test_interview_snapshot_lifecycle_and_candidate_isolation(client: TestClient) -> None:
    alice = _auth_headers(client, "alice@example.com")
    bob = _auth_headers(client, "bob@example.com")

    created = client.post(
        "/api/v1/interviews",
        headers=alice,
        json={
            "job_role": "SDE",
            "experience_level": "Fresher",
            "interview_type": "DSA",
            "difficulty": "Easy",
            "programming_language": "python",
            "duration_minutes": 30,
        },
    )
    assert created.status_code == 201
    iv = created.json()
    interview_id = iv["id"]
    assert iv["status"] == "CREATED"
    assert iv["config_snapshot"]["programming_language"] == "python"
    assert len(iv["questions"]) == 2

    # Bob cannot access Alice's interview
    forbidden = client.get(f"/api/v1/interviews/{interview_id}", headers=bob)
    assert forbidden.status_code == 403

    # Legal state transitions: CREATED -> CODING -> PAUSED -> CODING -> COMPLETED
    started = client.post(f"/api/v1/interviews/{interview_id}/start", headers=alice)
    assert started.status_code == 200
    assert started.json()["status"] == "CODING"
    assert started.json()["started_at"] is not None

    paused = client.post(f"/api/v1/interviews/{interview_id}/pause", headers=alice)
    assert paused.status_code == 200
    assert paused.json()["status"] == "PAUSED"

    resumed = client.post(f"/api/v1/interviews/{interview_id}/resume", headers=alice)
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "CODING"

    completed = client.post(f"/api/v1/interviews/{interview_id}/complete", headers=alice)
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"

    # Illegal transition after COMPLETED must fail with 409
    illegal = client.post(f"/api/v1/interviews/{interview_id}/pause", headers=alice)
    assert illegal.status_code == 409
