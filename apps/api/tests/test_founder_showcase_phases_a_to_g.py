from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.middleware import redact_query_string
from app.infrastructure.database.session import get_db
from app.integrations.llm.client import (
    clear_llm_discovery_cache,
    resolve_llm_runtime,
)
from app.integrations.llm.models import LLMCallLog


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "FounderPassword123!",
            "full_name": "Founder Audit Verifier",
            "target_role": "AI/ML",
            "experience_level": "Senior",
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def _ollama_reachable() -> bool:
    try:
        r = httpx.get("http://localhost:11434/api/tags", timeout=1.0)
        return r.status_code == 200 and len(r.json().get("models") or []) > 0
    except Exception:
        return False


def test_websocket_single_use_subprotocol_ticket_and_log_redaction(client: TestClient) -> None:
    assert (
        redact_query_string("token=secret123&after_sequence=2&ticket=abc&api_key=xyz")
        == "token=[REDACTED]&after_sequence=2&ticket=[REDACTED]&api_key=[REDACTED]"
    )

    headers = _auth_headers(client, "wsticket@maitreyi.ai")
    iv = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "job_role": "AI/ML",
            "experience_level": "Senior",
            "interview_type": "AI/ML",
            "difficulty": "Hard",
            "programming_language": "python",
            "duration_minutes": 15,
            "question_slug": "causal-scaled-dot-product-attention",
        },
    ).json()
    iv_id = iv["id"]

    ticket_resp = client.post("/api/v1/auth/ws-ticket", headers=headers, json={"interview_id": iv_id})
    assert ticket_resp.status_code == 201
    ticket = ticket_resp.json()["ticket"]

    # Connect via Sec-WebSocket-Protocol with ZERO credentials in the URL
    with client.websocket_connect(
        f"/ws/interviews/{iv_id}?after_sequence=0",
        subprotocols=["maitreyi.v1", f"ticket.{ticket}"],
    ) as ws:
        sync = ws.receive_json()
        assert sync["type"] == "session.synchronized"
        assert sync["interview_id"] == iv_id

    # Replaying the consumed single-use ticket MUST be rejected!
    with pytest.raises(Exception):
        with client.websocket_connect(
            f"/ws/interviews/{iv_id}?after_sequence=0",
            subprotocols=["maitreyi.v1", f"ticket.{ticket}"],
        ) as ws_replay:
            ws_replay.receive_json()


def test_30_problem_bank_founder_demo_bootstrap_and_reset(client: TestClient) -> None:
    headers = _auth_headers(client, "bank30@maitreyi.ai")
    ver = client.post("/api/v1/questions/verify-bank", headers=headers)
    assert ver.status_code == 200
    v_data = ver.json()
    assert v_data["total_questions"] == 30
    assert v_data["all_valid"] is True, f"Bank failures: {v_data['failures']}"

    boot = client.post("/api/v1/demo/bootstrap")
    assert boot.status_code == 201
    b_data = boot.json()
    assert b_data["access_token"]
    sessions = b_data["showcase_sessions"]
    demo_headers = {"Authorization": f"Bearer {b_data['access_token']}"}

    rep_a = client.get(f"/api/v1/reports/{sessions['candidate_a_code_only_interview_id']}", headers=demo_headers).json()
    rep_b = client.get(f"/api/v1/reports/{sessions['candidate_b_ai_fluent_interview_id']}", headers=demo_headers).json()
    rep_c = client.get(f"/api/v1/reports/{sessions['candidate_c_debugger_interview_id']}", headers=demo_headers).json()

    assert rep_a["payload"]["summary"]["candidate_archetype"] == "CODE_ONLY_UNVERIFIED_REASONING"
    assert rep_b["payload"]["summary"]["candidate_archetype"] == "AI_FLUENT_ARCHITECT"
    assert rep_b["payload"]["summary"]["overall_score"] > rep_a["payload"]["summary"]["overall_score"]
    assert rep_c["payload"]["summary"]["overall_score"] > rep_a["payload"]["summary"]["overall_score"]
    assert "integrity_summary" in rep_a["payload"]

    # Verify unauthenticated reset is blocked (401) while demo_sandbox token reset cleanly rebuilds state
    unauth_rst = client.post("/api/v1/demo/reset")
    assert unauth_rst.status_code == 401
    rst = client.post("/api/v1/demo/reset", headers=demo_headers)
    assert rst.status_code == 201
    assert rst.json()["showcase_sessions"]["live_aiml_interview_id"]


def test_jd_intelligence_and_multi_file_git_repo_agentic_workspace(client: TestClient) -> None:
    headers = _auth_headers(client, "jd.repo@maitreyi.ai")

    # 1. Phase B: JD-to-Interview Engine
    jd_plan = client.post(
        "/api/v1/jd/analyze",
        headers=headers,
        json={
            "title": "Senior LLM & RAG Engineer",
            "raw_jd_text": (
                "We need a Senior ML Engineer experienced in Transformers, causal attention, "
                "LoRA fine-tuning, Hybrid RAG BM25 + vector retrieval, and probability calibration ECE. "
                "Nice to have: distributed consistent hashing and rate limiting."
            ),
        },
    )
    assert jd_plan.status_code == 201
    plan_id = jd_plan.json()["id"]
    assert jd_plan.json()["interview_type"] == "AI/ML"
    assert len(jd_plan.json()["selected_question_slugs"]) >= 2

    launched = client.post(f"/api/v1/jd/plans/{plan_id}/publish", headers=headers)
    assert launched.status_code == 200
    assert launched.json()["launched_interview_id"]

    # 2. Phase C: Multi-File Git Repository Agentic Workspace
    templates = client.get("/api/v1/repo-workspaces/templates", headers=headers)
    assert templates.status_code == 200
    assert len(templates.json()) >= 2

    repo_sess = client.post(
        "/api/v1/repo-workspaces",
        headers=headers,
        json={"template_slug": "repo-aiml-rag-service"},
    )
    assert repo_sess.status_code == 201
    sid = repo_sess.json()["id"]
    assert "rag_service/retriever.py" in repo_sess.json()["files"]

    # Path traversal blocked
    trav = client.get(f"/api/v1/repo-workspaces/{sid}/file?path=../../pyproject.toml", headers=headers)
    assert trav.status_code == 400

    # Baseline pytest fails with 3 defects
    initial_run = client.post(f"/api/v1/repo-workspaces/{sid}/run-tests", headers=headers)
    assert initial_run.status_code == 200
    assert initial_run.json()["verdict"] == "TESTS_FAILING"
    assert initial_run.json()["failed"] == 3

    # Fix file 1 manually as candidate + commit
    fixed_retriever = (
        "from fractions import Fraction\n\n"
        "def fuse_rankings(ranked_lists: list[list[int]], k_const: int = 60, top_n: int = 5) -> list[int]:\n"
        "    scores: dict[int, Fraction] = {}\n"
        "    for rlist in ranked_lists:\n"
        "        for rank_1, doc_id in enumerate(rlist, start=1):\n"
        "            scores[doc_id] = scores.get(doc_id, Fraction(0, 1)) + Fraction(1, k_const + rank_1)\n"
        "    return sorted(scores.keys(), key=lambda d: (-scores[d], d))[:top_n]\n"
    )
    client.put(
        f"/api/v1/repo-workspaces/{sid}/file",
        headers=headers,
        json={"path": "rag_service/retriever.py", "content": fixed_retriever},
    )
    client.post(
        f"/api/v1/repo-workspaces/{sid}/commit",
        headers=headers,
        json={"message": "Fix 1-based RRF rank and ascending doc_id tie-break"},
    )

    # Fix files 2 & 3 via Repo Agent diff proposal -> ACCEPT (testing rollback cycle too!)
    prop2 = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/propose",
        headers=headers,
        json={"target_file": "rag_service/context_packer.py", "prompt": "Enforce strict max_words budget and skip oversized chunks"},
    ).json()
    client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/actions/{prop2['id']}/decide",
        headers=headers,
        json={"action": "ACCEPT"},
    )
    # Test rollback -> re-propose & accept
    rb = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/actions/{prop2['id']}/decide",
        headers=headers,
        json={"action": "ROLLBACK"},
    )
    assert rb.status_code == 200
    assert rb.json()["decision"] == "ROLLED_BACK"

    prop2b = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/propose",
        headers=headers,
        json={"target_file": "rag_service/context_packer.py", "prompt": "Re-apply strict max_words budget fix"},
    ).json()
    client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/actions/{prop2b['id']}/decide",
        headers=headers,
        json={"action": "ACCEPT"},
    )

    prop3 = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/propose",
        headers=headers,
        json={"target_file": "rag_service/cache.py", "prompt": "Refresh LRU order on PrefixBlockCache.get hit"},
    ).json()
    dec3 = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/actions/{prop3['id']}/decide",
        headers=headers,
        json={"action": "ACCEPT"},
    )
    assert dec3.status_code == 200

    # All 3 multi-file tests now PASS!
    final_run = client.post(f"/api/v1/repo-workspaces/{sid}/run-tests", headers=headers)
    assert final_run.status_code == 200
    assert final_run.json()["verdict"] == "ACCEPTED", final_run.json()["output"]
    assert final_run.json()["passed"] == 3
    assert final_run.json()["failed"] == 0

    git_telemetry = client.get(f"/api/v1/repo-workspaces/{sid}/git", headers=headers).json()
    prov = git_telemetry["provenance_summary"]
    assert prov["candidate_commits"] == 1
    assert prov["agent_patches_accepted"] == 3
    assert prov["agent_rollbacks"] == 1
    assert 0.0 < prov["ai_contribution_ratio"] < 1.0


def test_multi_rater_human_agreement_fairness_and_calibration_research_study(
    client: TestClient,
) -> None:
    headers = _auth_headers(client, "research@maitreyi.ai")
    res = client.post("/api/v1/observability/research-validation", headers=headers)
    assert res.status_code == 200
    study = res.json()

    assert study["samples_evaluated"] == 20
    assert study["dev_samples_count"] == 12
    assert study["heldout_samples_count"] == 8
    assert study["inter_rater_reliability"]["pairwise_pearson_r"] >= 0.95
    assert study["inter_rater_reliability"]["icc_2_1_single_rater_absolute"] >= 0.90
    assert study["ai_to_human_agreement"]["pearson_r"] >= 0.85
    assert study["ai_to_human_agreement"]["spearman_rho"] >= 0.85
    assert study["split_breakdown"]["heldout_validation_split"]["pearson_r"] >= 0.85
    assert study["classification_error_analysis"]["f1_score"] >= 0.85
    assert study["invariance_and_calibration"]["counterfactual_demographic_delta_points"] == 0.0
    assert study["invariance_and_calibration"]["counterfactual_esl_phrasing_delta_points"] <= 4.0
    assert study["evidence_discipline"]["unassisted_ai_fluency_marked_not_observed"] is True
    assert study["archetype_separation"]["verified"] is True


@pytest.mark.skipif(not _ollama_reachable(), reason="Local Ollama daemon not running in CI")
def test_p02_live_neural_qwen_llm_full_e2e_interview_journey(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    P0.2 Critical Requirement:
    Verifies the complete Register -> Configure -> Interview -> Code -> Execute -> Explain ->
    Follow-up -> Evaluate -> Report -> Replay sequence against the REAL local Qwen LLM (`ollama_local`)!
    """
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "local_llm")
    clear_llm_discovery_cache()

    try:
        rt = resolve_llm_runtime(force_refresh=True)
        assert rt.is_live_neural_llm is True
        assert rt.provider == "ollama_local"

        headers = _auth_headers(client, "live.qwen.e2e@maitreyi.ai")
        iv = client.post(
            "/api/v1/interviews",
            headers=headers,
            json={
                "job_role": "AI/ML",
                "experience_level": "Senior",
                "interview_type": "AI/ML",
                "difficulty": "Medium",
                "programming_language": "python",
                "duration_minutes": 15,
                "question_slug": "lora-low-rank-adapter-forward",
            },
        ).json()
        iv_id = iv["id"]

        intro = client.post(f"/api/v1/interviewer/{iv_id}/introduce", headers=headers)
        assert intro.status_code == 200

        lora_solution = (
            "def lora_forward(w0: list[list[int]], a: list[list[int]], b: list[list[int]], x: list[int], alpha: int) -> list[int]:\n"
            "    r = len(a)\n"
            "    scale = alpha // r\n"
            "    ax = [sum(a[k][j] * x[j] for j in range(len(x))) for k in range(r)]\n"
            "    return [sum(w0[i][j] * x[j] for j in range(len(x))) + scale * sum(b[i][k] * ax[k] for k in range(r)) for i in range(len(w0))]\n"
        )
        sub = client.post(
            "/api/v1/submissions",
            headers=headers,
            json={
                "question_id": "lora-low-rank-adapter-forward",
                "interview_id": iv_id,
                "language": "python",
                "mode": "submit",
                "source_code": lora_solution,
            },
        )
        assert sub.status_code == 201
        assert sub.json()["execution_result"]["verdict"] == "ACCEPTED"

        probe = client.post(f"/api/v1/interviewer/{iv_id}/probe-submission", headers=headers)
        assert probe.status_code == 200
        assert len(probe.json()["message"]) >= 15

        ans = client.post(
            f"/api/v1/interviewer/{iv_id}/respond",
            headers=headers,
            json={
                "message": (
                    "Computing A@x first projects x into rank r in O(r * d_in), avoiding materializing B@A, "
                    "so total complexity is O(d_out*d_in + r*(d_in+d_out)) time and O(d_out + r) space. "
                    "Initializing B=0 ensures the adapter starts as an exact identity delta over W0."
                )
            },
        )
        assert ans.status_code == 200

        ev = client.post(f"/api/v1/evaluations/{iv_id}/evaluate", headers=headers)
        assert ev.status_code == 200
        assert ev.json()["overall_score"] >= 75.0

        rep = client.get(f"/api/v1/reports/{iv_id}", headers=headers)
        assert rep.status_code == 200

        replay = client.get(f"/api/v1/interviews/{iv_id}/replay", headers=headers)
        assert replay.status_code == 200
        assert replay.json()["integrity"]["replay_verified"] is True

        # Confirm real ollama_local LLM calls were logged in llm_call_logs!
        override_fn = client.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
        db = next(override_fn())
        try:
            ollama_logs = list(
                db.scalars(
                    select(LLMCallLog).where(
                        LLMCallLog.interview_id == iv_id,
                        LLMCallLog.provider == "ollama_local",
                        LLMCallLog.status == "success",
                    )
                ).all()
            )
            assert len(ollama_logs) >= 1, "Expected at least one live ollama_local LLM completion!"
        finally:
            db.close()
    finally:
        clear_llm_discovery_cache()
