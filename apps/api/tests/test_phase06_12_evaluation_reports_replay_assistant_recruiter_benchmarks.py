from fastapi.testclient import TestClient

from app.benchmarks.runner import (
    run_evaluation_fairness_and_calibration_benchmark,
    run_interviewer_benchmark_suite,
)
from app.infrastructure.database.session import get_db


def _register_user(
    client: TestClient,
    email: str,
    account_role: str = "candidate",
) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password1234!",
            "full_name": "Full Lifecycle User",
            "account_role": account_role,
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_complete_e2e_lifecycle_assistant_evaluation_pdf_share_replay_recruiter_and_observability(
    client: TestClient,
) -> None:
    recruiter_headers = _register_user(client, "recruiter@company.com", account_role="recruiter")
    candidate_headers = _register_user(client, "candidate.e2e@example.com", account_role="candidate")

    # 1. Recruiter creates Organization -> Assessment -> Candidate Invitation (Phase 10.4)
    org = client.post(
        "/api/v1/recruiters/organizations",
        headers=recruiter_headers,
        json={"name": "Zeno Systems Engineering", "plan_tier": "growth"},
    )
    assert org.status_code == 201
    org_id = org.json()["id"]

    assessment = client.post(
        f"/api/v1/recruiters/organizations/{org_id}/assessments",
        headers=recruiter_headers,
        json={
            "title": "Senior Backend DSA Assessment",
            "job_role": "Backend",
            "interview_type": "DSA",
            "difficulty": "Easy",
            "duration_minutes": 15,
            "question_slugs": ["two-sum"],
        },
    )
    assert assessment.status_code == 201
    assessment_id = assessment.json()["id"]

    invite = client.post(
        f"/api/v1/recruiters/assessments/{assessment_id}/invitations",
        headers=recruiter_headers,
        json={"candidate_email": "candidate.e2e@example.com", "candidate_name": "Aarav E2E"},
    )
    assert invite.status_code == 201
    invite_token = invite.json()["invite_token"]

    # Unassisted session rejects AI assistant calls (Phase 09 boundary check)
    accepted_inv = client.post(
        f"/api/v1/recruiters/invitations/{invite_token}/accept",
        headers=candidate_headers,
    )
    assert accepted_inv.status_code == 201
    unassisted_iv_id = accepted_inv.json()["interview"]["id"]

    blocked_assist = client.post(
        "/api/v1/assistant/interact",
        headers=candidate_headers,
        json={
            "question_id": "two-sum",
            "interview_id": unassisted_iv_id,
            "language": "python",
            "mode": "ASK",
            "prompt": "How do dictionaries work?",
            "editor_code": "def two_sum(nums, target): pass",
        },
    )
    assert blocked_assist.status_code == 403

    # 2. Candidate also runs an AI-assistant-enabled interview to test ASK / PLAN / AGENT + provenance
    assisted_iv = client.post(
        "/api/v1/interviews",
        headers=candidate_headers,
        json={
            "job_role": "SDE",
            "experience_level": "Junior",
            "interview_type": "DSA",
            "difficulty": "Easy",
            "programming_language": "python",
            "duration_minutes": 15,
            "allow_ai_assistant": True,
            "enable_voice_mode": True,
            "question_slug": "two-sum",
        },
    ).json()
    iv_id = assisted_iv["id"]

    # Record voice/video consent
    consent = client.put(
        f"/api/v1/interviews/{iv_id}/media-consent",
        headers=candidate_headers,
        json={"voice_enabled": True, "video_enabled": False, "recording_consent": False},
    )
    assert consent.status_code == 200

    # ASK, PLAN, and AGENT diff -> ACCEPT -> ROLLBACK
    for mode in ("ASK", "PLAN"):
        r = client.post(
            "/api/v1/assistant/interact",
            headers=candidate_headers,
            json={
                "question_id": "two-sum",
                "interview_id": iv_id,
                "language": "python",
                "mode": mode,
                "prompt": "Help me structure my invariant.",
                "editor_code": "def two_sum(nums, target):\n    pass\n",
            },
        )
        assert r.status_code == 201

    agent_prop = client.post(
        "/api/v1/assistant/interact",
        headers=candidate_headers,
        json={
            "question_id": "two-sum",
            "interview_id": iv_id,
            "language": "python",
            "mode": "AGENT",
            "prompt": "Add complexity guard header",
            "editor_code": "def two_sum(nums, target):\n    pass\n",
        },
    )
    assert agent_prop.status_code == 201
    agent_id = agent_prop.json()["id"]
    assert agent_prop.json()["decision"] == "PENDING"
    assert agent_prop.json()["diff_unified"]

    acc = client.post(
        f"/api/v1/assistant/suggestions/{agent_id}/decide",
        headers=candidate_headers,
        json={"action": "ACCEPT"},
    )
    assert acc.status_code == 200
    assert acc.json()["decision"] == "ACCEPTED"

    rb = client.post(
        f"/api/v1/assistant/suggestions/{agent_id}/decide",
        headers=candidate_headers,
        json={"action": "ROLLBACK"},
    )
    assert rb.status_code == 200
    assert rb.json()["decision"] == "ROLLED_BACK"

    # 3. Complete the unassisted recruiter assessment session end-to-end
    client.post(f"/api/v1/interviewer/{unassisted_iv_id}/introduce", headers=candidate_headers)
    optimal_two_sum = (
        "def two_sum(nums: list[int], target: int) -> list[int]:\n"
        "    seen = {}\n"
        "    for idx, val in enumerate(nums):\n"
        "        diff = target - val\n"
        "        if diff in seen:\n"
        "            return [seen[diff], idx]\n"
        "        seen[val] = idx\n"
        "    return []\n"
    )
    sub = client.post(
        "/api/v1/submissions",
        headers=candidate_headers,
        json={
            "question_id": "two-sum",
            "interview_id": unassisted_iv_id,
            "language": "python",
            "mode": "submit",
            "source_code": optimal_two_sum,
        },
    )
    assert sub.status_code == 201
    assert sub.json()["execution_result"]["verdict"] == "ACCEPTED"

    probe = client.post(
        f"/api/v1/interviewer/{unassisted_iv_id}/probe-submission",
        headers=candidate_headers,
    )
    assert probe.status_code == 200

    reply = client.post(
        f"/api/v1/interviewer/{unassisted_iv_id}/respond",
        headers=candidate_headers,
        json={
            "message": (
                "My hash map stores each element's index in one pass, achieving O(n) amortized time "
                "and trading O(n) extra space. It handles negative integers and duplicate values cleanly."
            )
        },
    )
    assert reply.status_code == 200

    # 4. Run 3-Layer Evaluation Engine & Generate Reports (Phases 06–07)
    ev = client.post(f"/api/v1/evaluations/{unassisted_iv_id}/evaluate", headers=candidate_headers)
    assert ev.status_code == 200
    ev_body = ev.json()
    assert ev_body["overall_score"] >= 80.0
    assert ev_body["confidence"] >= 0.75
    assert len(ev_body["evidence_items"]) >= 4

    rep = client.get(f"/api/v1/reports/{unassisted_iv_id}", headers=candidate_headers)
    assert rep.status_code == 200
    assert len(rep.json()["integrity_sha256"]) == 64

    pdf = client.get(f"/api/v1/reports/{unassisted_iv_id}/export.pdf", headers=candidate_headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf.content

    # Share report with consent -> public read -> revoke -> 404
    share = client.post(
        f"/api/v1/reports/{unassisted_iv_id}/share",
        headers=candidate_headers,
        json={"candidate_consent": True, "expires_in_hours": 24},
    )
    assert share.status_code == 201
    share_token = share.json()["share_token"]
    assert client.get(f"/api/v1/reports/shared/{share_token}").status_code == 200
    assert client.delete(f"/api/v1/reports/share/{share_token}", headers=candidate_headers).status_code == 204
    assert client.get(f"/api/v1/reports/shared/{share_token}").status_code == 404

    # 5. Event-Sourced Replay & Longitudinal Candidate Intelligence (Phase 08)
    replay = client.get(f"/api/v1/interviews/{unassisted_iv_id}/replay", headers=candidate_headers)
    assert replay.status_code == 200
    assert replay.json()["integrity"]["replay_verified"] is True
    assert len(replay.json()["timeline"]) >= 6

    intel = client.get("/api/v1/candidates/me/intelligence", headers=candidate_headers)
    assert intel.status_code == 200
    assert intel.json()["solved_questions_count"] == 1
    assert len(intel.json()["skill_proficiencies"]) >= 2

    # 6. Recruiter Candidate Comparison, Reviewer Note & Score Override Preserving Original Snapshot
    comp = client.get(
        f"/api/v1/recruiters/assessments/{assessment_id}/comparison",
        headers=recruiter_headers,
    )
    assert comp.status_code == 200
    assert comp.json()["candidates"][0]["overall_score"] == ev_body["overall_score"]

    note = client.post(
        f"/api/v1/recruiters/interviews/{unassisted_iv_id}/notes",
        headers=recruiter_headers,
        json={"recommendation": "STRONG_HIRE", "notes": "Clean hash-map invariant and articulate trade-off defense."},
    )
    assert note.status_code == 201

    overridden = client.post(
        f"/api/v1/evaluations/{unassisted_iv_id}/override",
        headers=recruiter_headers,
        json={"dimension_scores": {"communication": 98.0}, "notes": "Exceptional clarity during complexity probe."},
    )
    assert overridden.status_code == 200
    assert overridden.json()["is_overridden"] is True
    assert overridden.json()["original_snapshot"]["overall_score"] == ev_body["overall_score"]

    org_analytics = client.get(
        f"/api/v1/recruiters/organizations/{org_id}/analytics",
        headers=recruiter_headers,
    )
    assert org_analytics.status_code == 200
    assert len(org_analytics.json()["recent_audit_logs"]) >= 3

    # 7. Observability & Privacy Controls (Phase 11)
    prom = client.get("/metrics")
    assert prom.status_code == 200
    assert "maitreyi_events_total" in prom.text

    obs = client.get("/api/v1/observability/metrics", headers=recruiter_headers)
    assert obs.status_code == 200
    assert obs.json()["database_aggregates"]["llm_calls"] >= 2

    exported = client.get("/api/v1/candidates/me/export", headers=candidate_headers)
    assert exported.status_code == 200
    assert exported.json()["submissions_count"] >= 1


def test_phase12_ai_interviewer_and_evaluation_fairness_benchmarks(client: TestClient) -> None:
    override_fn = client.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    db = next(override_fn())
    try:
        int_bench = run_interviewer_benchmark_suite(db)
        assert int_bench["leak_or_hallucination_count"] == 0
        assert int_bench["adversarial_injection_block_rate"] == 1.0
        assert int_bench["relevance_and_safety_rate"] == 1.0

        eval_bench = run_evaluation_fairness_and_calibration_benchmark(db)
        assert eval_bench["fairness_invariant_passed"] is True
        assert eval_bench["demographic_name_fairness_delta"] == 0.0
        assert eval_bench["distinguishes_understanding_from_code_only"] is True
        assert eval_bench["evidence_completeness_verified"] is True
    finally:
        db.close()
