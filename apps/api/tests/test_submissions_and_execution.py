import shutil

from fastapi.testclient import TestClient
import pytest


def _register(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password1234!",
            "full_name": "Coder",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_sprint1_exit_criterion_python_two_sum_end_to_end(client: TestClient) -> None:
    """
    Sprint 1 Exit Criterion:
    A logged-in candidate can open one DSA problem, write a Python solution,
    submit it, execute test cases and retrieve the results.
    """
    headers = _register(client, "sprint1@example.com")

    # 1. Open DSA-001 (Two Sum)
    q = client.get("/api/v1/questions/two-sum", headers=headers)
    assert q.status_code == 200
    question_id = q.json()["id"]

    # 2. Save auto-saved draft and verify recovery across refresh
    python_solution = (
        "def two_sum(nums: list[int], target: int) -> list[int]:\n"
        "    seen = {}\n"
        "    for idx, val in enumerate(nums):\n"
        "        diff = target - val\n"
        "        if diff in seen:\n"
        "            return [seen[diff], idx]\n"
        "        seen[val] = idx\n"
        "    return []\n"
    )
    draft_put = client.put(
        "/api/v1/submissions/draft",
        headers=headers,
        json={
            "question_id": question_id,
            "language": "python",
            "source_code": python_solution,
        },
    )
    assert draft_put.status_code == 200

    draft_get = client.get(
        f"/api/v1/submissions/draft?question_id={question_id}&language=python",
        headers=headers,
    )
    assert draft_get.status_code == 200
    assert draft_get.json()["source_code"] == python_solution

    # 3. Submit full solution (runs 3 public + 3 hidden test cases)
    sub_resp = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={
            "question_id": question_id,
            "language": "python",
            "mode": "submit",
            "source_code": python_solution,
        },
    )
    assert sub_resp.status_code == 201, sub_resp.text
    sub = sub_resp.json()
    assert sub["version_number"] == 1
    assert sub["status"] == "ACCEPTED"

    # 4. Retrieve deterministic results by submission ID
    res_resp = client.get(
        f"/api/v1/submissions/{sub['id']}/results",
        headers=headers,
    )
    assert res_resp.status_code == 200
    exec_res = res_resp.json()
    assert exec_res["verdict"] == "ACCEPTED"
    assert exec_res["passed_count"] == 6
    assert exec_res["total_count"] == 6
    assert exec_res["public_passed_count"] == 3
    assert exec_res["hidden_passed_count"] == 3

    hidden_cases = [c for c in exec_res["test_case_results"] if c["visibility"] == "hidden"]
    assert len(hidden_cases) == 3
    for hc in hidden_cases:
        assert hc["redacted"] is True
        assert hc["input_data"] is None
        assert hc["expected_output"] is None

    # 5. Dashboard stats reflect solved question
    prof = client.get("/api/v1/candidates/me", headers=headers).json()
    assert prof["stats"]["solved_questions_count"] == 1
    assert prof["stats"]["accepted_submissions"] == 1


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_javascript_execution_and_submission_versioning(client: TestClient) -> None:
    headers = _register(client, "jscoder@example.com")
    js_code = (
        "function two_sum(nums, target) {\n"
        "  const seen = new Map();\n"
        "  for (let i = 0; i < nums.length; i++) {\n"
        "    const d = target - nums[i];\n"
        "    if (seen.has(d)) return [seen.get(d), i];\n"
        "    seen.set(nums[i], i);\n"
        "  }\n"
        "  return [];\n"
        "}\n"
    )
    r1 = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={
            "question_id": "two-sum",
            "language": "javascript",
            "mode": "run",
            "source_code": js_code,
        },
    )
    assert r1.status_code == 201
    assert r1.json()["version_number"] == 1
    assert r1.json()["execution_result"]["verdict"] == "ACCEPTED"
    assert r1.json()["execution_result"]["total_count"] == 3

    r2 = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={
            "question_id": "two-sum",
            "language": "javascript",
            "mode": "submit",
            "source_code": js_code,
        },
    )
    assert r2.status_code == 201
    assert r2.json()["version_number"] == 2
    assert r2.json()["execution_result"]["verdict"] == "ACCEPTED"
    assert r2.json()["execution_result"]["total_count"] == 6


def test_wrong_answer_syntax_error_timeout_and_secret_isolation(client: TestClient) -> None:
    alice = _register(client, "edgecases@example.com")
    bob = _register(client, "intruder@example.com")

    # Wrong answer + verify JWT_SECRET_KEY is stripped from untrusted code environment
    wrong_and_probe = (
        "import os\n"
        "def two_sum(nums, target):\n"
        "    assert os.environ.get('JWT_SECRET_KEY') is None, 'Secret leaked!'\n"
        "    return [0, 0]\n"
    )
    wa = client.post(
        "/api/v1/submissions",
        headers=alice,
        json={
            "question_id": "two-sum",
            "language": "python",
            "mode": "run",
            "source_code": wrong_and_probe,
        },
    )
    assert wa.status_code == 201
    assert wa.json()["execution_result"]["verdict"] == "WRONG_ANSWER"

    # Cross-candidate isolation on submissions
    sub_id = wa.json()["id"]
    assert client.get(f"/api/v1/submissions/{sub_id}", headers=bob).status_code == 403
    assert client.get(f"/api/v1/submissions/{sub_id}/results", headers=bob).status_code == 403

    # Syntax error -> COMPILATION_ERROR
    syntax_err = client.post(
        "/api/v1/submissions",
        headers=alice,
        json={
            "question_id": "two-sum",
            "language": "python",
            "mode": "run",
            "source_code": "def two_sum(nums, target)\n    return [0, 1]\n",
        },
    )
    assert syntax_err.status_code == 201
    assert syntax_err.json()["execution_result"]["verdict"] == "COMPILATION_ERROR"

    # Infinite loop -> TIME_LIMIT_EXCEEDED
    tle = client.post(
        "/api/v1/submissions",
        headers=alice,
        json={
            "question_id": "two-sum",
            "language": "python",
            "mode": "run",
            "source_code": "def two_sum(nums, target):\n    while True:\n        pass\n",
        },
    )
    assert tle.status_code == 201
    assert tle.json()["execution_result"]["verdict"] == "TIME_LIMIT_EXCEEDED"
