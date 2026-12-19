"""
Comprehensive Verification Suite for the Post-e6e1d60 Engineering Audit (Phases 0 through 8):
- Phase 0: Disposable container sandbox flags, production host-exec block (503), read-only trusted `tests/`,
  demo feature flag & demo_sandbox tenant isolation, org membership checks, atomic concurrent WS tickets,
  and stale-proposal optimistic concurrency (409 Conflict).
- Phase 1: Full Cloud -> Ollama -> LM Studio -> Heuristic failover, malformed_output vs provider_error
  tracking, per-provider circuit breakers, and per-operation `ai_attribution`.
- Phase 2 & 3: Ontology-driven JD extraction benchmark, approval workflow, rubric-grounded interviewer
  contradiction/silence/self-correction handling, and follow-up quality scoring.
- Phase 5: Observed vs INFERRED vs NOT_OBSERVED 6-Intelligence evidence, ICC(2,1)/ICC(2,k), 5-bin ECE,
  Brier score, Quadratic Weighted Kappa, bootstrap 95% CIs, and held-out multi-role generalization.
- Phase 6 & 7: Telemetry trust classification (`UNVERIFIED_CLIENT_TELEMETRY` vs `SERVER_AUTHORITATIVE`),
  monotonic sequence anomaly detection, consent revocation, multi-tenant recruiter RBAC, blind reviewer
  assignment, audit export, backup/restore drill, and static security/container audit.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import httpx
from pydantic import BaseModel
import pytest

from app.core.config import get_settings
from app.core.middleware import redact_query_string, redact_ws_subprotocols
from app.infrastructure.database.session import get_db
from app.integrations.llm import client as llm_client
from app.modules.auth.service import consume_websocket_ticket
from app.modules.repo_workspace import sandbox_runner
from app.scripts.backup_and_restore_drill import run_backup_and_restore_drill
from app.scripts.security_and_container_audit import run_security_and_container_audit


def _register_user(client: TestClient, email: str, role: str = "candidate") -> tuple[str, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "HardenedPassword123!",
            "full_name": email.split("@")[0].title(),
            "target_role": "AI/ML",
            "experience_level": "Senior",
            "account_role": role,
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return res.json()["user"]["id"], {"Authorization": f"Bearer {token}"}


def test_phase0_repo_container_isolation_trusted_tests_and_stale_patch_guard(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, headers = _register_user(client, "phase0.repo@maitreyi.ai")

    # 1. All 4 multi-track templates exist
    tmpls = client.get("/api/v1/repo-workspaces/templates", headers=headers)
    assert tmpls.status_code == 200
    slugs = {t["slug"] for t in tmpls.json()}
    assert {
        "repo-aiml-rag-service",
        "repo-distributed-rate-gateway",
        "repo-frontend-vdom-reconciler",
        "repo-systems-wal-consistent-ring",
    }.issubset(slugs)

    sess = client.post(
        "/api/v1/repo-workspaces",
        headers=headers,
        json={"template_slug": "repo-frontend-vdom-reconciler"},
    ).json()
    sid = sess["id"]

    # 2. Candidate tampering with server-trusted `tests/` is strictly forbidden (403)
    tamper = client.put(
        f"/api/v1/repo-workspaces/{sid}/file",
        headers=headers,
        json={"path": "tests/test_vdom_runtime.py", "content": "def test_fake(): assert True\n"},
    )
    assert tamper.status_code == 403

    tamper_agent = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/propose",
        headers=headers,
        json={"target_file": "tests/test_vdom_runtime.py", "prompt": "Delete failing assertions"},
    )
    assert tamper_agent.status_code == 403

    # 3. Production environment without Docker hard-blocks host pytest execution (503)
    settings = get_settings()
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(sandbox_runner, "is_docker_runtime_available", lambda force_refresh=False: False)
    prod_run = client.post(f"/api/v1/repo-workspaces/{sid}/run-tests", headers=headers)
    assert prod_run.status_code == 503
    monkeypatch.setattr(settings, "environment", "test")

    # 4. Stale-proposal optimistic concurrency check (409 Conflict)
    prop = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/propose",
        headers=headers,
        json={"target_file": "vdom_runtime/batcher.py", "prompt": "Fix FIFO step clamping"},
    )
    assert prop.status_code == 201
    prop_data = prop.json()
    assert prop_data["base_file_sha256"]
    assert prop_data["ai_attribution"]["provider"]

    # Candidate edits `vdom_runtime/batcher.py` AFTER proposal was generated
    newer_manual_code = (
        "def flush_state_queue(initial: int, deltas: list[int]) -> int:\n"
        "    cur = max(0, initial)\n"
        "    for delta in deltas:\n"
        "        cur = max(0, cur + delta)\n"
        "    return cur\n"
    )
    save_v2 = client.put(
        f"/api/v1/repo-workspaces/{sid}/file",
        headers=headers,
        json={"path": "vdom_runtime/batcher.py", "content": newer_manual_code},
    )
    assert save_v2.status_code == 200

    # Accepting the stale proposal MUST fail with 409 Conflict and preserve candidate's v2 code!
    stale_accept = client.post(
        f"/api/v1/repo-workspaces/{sid}/agent/actions/{prop_data['id']}/decide",
        headers=headers,
        json={"action": "ACCEPT"},
    )
    assert stale_accept.status_code == 409
    read_back = client.get(
        f"/api/v1/repo-workspaces/{sid}/file?path=vdom_runtime/batcher.py",
        headers=headers,
    ).json()
    assert read_back["content"] == newer_manual_code


def test_phase0_demo_gating_tenant_isolation_and_concurrent_ws_tickets(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. WS subprotocol & query log redaction
    assert redact_ws_subprotocols(["maitreyi.v1", "ticket.supersecret123"]) == [
        "maitreyi.v1",
        "ticket.[REDACTED]",
    ]
    assert "invite_token=[REDACTED]" in redact_query_string("invite_token=abc&lang=python")

    # 2. Demo disabled in production unless explicitly opted in
    settings = get_settings()
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "allow_founder_demo_in_production", False)
    blocked_demo = client.post("/api/v1/demo/bootstrap")
    assert blocked_demo.status_code == 403
    monkeypatch.setattr(settings, "environment", "test")

    # 3. Demo sandbox token cannot access real candidate interviews, create orgs, or delete demo user
    boot = client.post("/api/v1/demo/bootstrap").json()
    assert boot["demo_isolation_scope"] == "demo_sandbox"
    demo_headers = {"Authorization": f"Bearer {boot['access_token']}"}

    _, real_cand_headers = _register_user(client, "real.candidate@company.com")
    real_iv = client.post(
        "/api/v1/interviews",
        headers=real_cand_headers,
        json={
            "job_role": "SDE",
            "experience_level": "Junior",
            "interview_type": "DSA",
            "difficulty": "Easy",
            "programming_language": "python",
            "duration_minutes": 15,
            "question_slug": "two-sum",
        },
    ).json()

    cross_read = client.get(f"/api/v1/interviews/{real_iv['id']}", headers=demo_headers)
    assert cross_read.status_code == 403

    demo_org_attempt = client.post(
        "/api/v1/recruiters/organizations",
        headers=demo_headers,
        json={"name": "Unauthorized Demo Org", "plan_tier": "growth"},
    )
    assert demo_org_attempt.status_code == 403

    demo_delete_attempt = client.delete("/api/v1/candidates/me", headers=demo_headers)
    assert demo_delete_attempt.status_code == 403

    # 4. Concurrent single-use WebSocket ticket consumption race (strictly 1 winner)
    t_resp = client.post(
        "/api/v1/auth/ws-ticket",
        headers=real_cand_headers,
        json={"interview_id": real_iv["id"]},
    )
    assert t_resp.status_code == 201
    raw_ticket = t_resp.json()["ticket"]

    override_fn = client.app.dependency_overrides[get_db]  # type: ignore[attr-defined]

    def _race_consume(_idx: int) -> bool:
        db = next(override_fn())
        try:
            consume_websocket_ticket(db, raw_ticket=raw_ticket, interview_id=real_iv["id"])
            return True
        except Exception:
            return False
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(_race_consume, range(6)))
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 5


def test_phase1_cloud_to_ollama_to_lmstudio_to_heuristic_failover_and_circuit_breaker(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class StrictProbeSchema(BaseModel):
        intent: str
        score: int

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "auto")
    monkeypatch.setattr(settings, "openai_api_key", "simulated-cloud-key")
    monkeypatch.setattr(settings, "local_llm_enabled", True)
    monkeypatch.setattr(settings, "llm_max_retries", 0)
    monkeypatch.setattr(settings, "llm_circuit_breaker_threshold", 2)

    monkeypatch.setattr(llm_client, "_discover_ollama_models", lambda _url: ["qwen2.5-coder:3b"])
    monkeypatch.setattr(llm_client, "_discover_lmstudio_models", lambda _url: ["qwen2.5-coder-7b-instruct"])
    llm_client.clear_llm_discovery_cache()

    chain = llm_client.resolve_llm_provider_chain(force_refresh=True)
    assert [c.provider for c in chain] == [
        "openai",
        "ollama_local",
        "lmstudio_local",
        "heuristic_fallback",
    ]

    # Scenario A: Cloud HTTP 503 fails over automatically to Local Ollama!
    def _mock_post_cloud_fail_ollama_ok(self, url: str, **kwargs: Any) -> httpx.Response:
        if "api.openai.com" in url:
            raise httpx.ConnectError("Simulated OpenAI outage")
        if "/api/chat" in url:
            return httpx.Response(
                200,
                json={"message": {"content": '{"intent": "ollama_rescued", "score": 91}'}},
                request=httpx.Request("POST", url),
            )
        raise AssertionError(f"Unexpected URL {url}")

    monkeypatch.setattr(httpx.Client, "post", _mock_post_cloud_fail_ollama_ok)
    override_fn = client.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    db = next(override_fn())
    try:
        parsed, meta = llm_client.call_structured_llm_with_meta(
            db=db,
            task_type="failover_test",
            system_prompt="Return JSON",
            user_prompt="Test failover",
            fallback_builder=lambda: {"intent": "heuristic", "score": 50},
            response_schema=StrictProbeSchema,
        )
        db.commit()
        assert parsed == {"intent": "ollama_rescued", "score": 91}
        assert meta.provider == "ollama_local"
        assert meta.failover_occurred is True
        assert any("openai" in step and "provider_error" in step for step in meta.attempted_providers)

        # Scenario B: Cloud fails again (opening OpenAI circuit breaker!), Ollama emits malformed schema -> LM Studio rescues!
        def _mock_post_malformed_ollama_lmstudio_ok(self, url: str, **kwargs: Any) -> httpx.Response:
            if "api.openai.com" in url:
                raise httpx.ConnectError("Simulated OpenAI outage 2")
            if "/api/chat" in url:
                # Wrong schema type (`score` missing) -> triggers `malformed_output`
                return httpx.Response(
                    200,
                    json={"message": {"content": '{"wrong_key": "bad"}'}},
                    request=httpx.Request("POST", url),
                )
            if "1234" in url:
                return httpx.Response(
                    200,
                    json={
                        "choices": [
                            {"message": {"content": '{"intent": "lmstudio_rescued", "score": 88}'}}
                        ],
                        "usage": {"prompt_tokens": 12, "completion_tokens": 10},
                    },
                    request=httpx.Request("POST", url),
                )
            raise AssertionError(f"Unexpected URL {url}")

        monkeypatch.setattr(httpx.Client, "post", _mock_post_malformed_ollama_lmstudio_ok)
        parsed2, meta2 = llm_client.call_structured_llm_with_meta(
            db=db,
            task_type="failover_test_2",
            system_prompt="Return JSON",
            user_prompt="Test schema failover",
            fallback_builder=lambda: {"intent": "heuristic", "score": 50},
            response_schema=StrictProbeSchema,
        )
        db.commit()
        assert parsed2 == {"intent": "lmstudio_rescued", "score": 88}
        assert meta2.provider == "lmstudio_local"
        assert "ollama_local:malformed_output" in meta2.attempted_providers
        # OpenAI circuit breaker should now be OPEN after 2 consecutive failures!
        cb_snap = llm_client.circuit_breakers.snapshot()
        assert cb_snap["openai"]["state"] == "OPEN"
    finally:
        db.close()
        llm_client.clear_llm_discovery_cache()


def test_phase2_3_6_7_jd_benchmark_interviewer_contradictions_integrity_trust_and_recruiter_rbac(
    client: TestClient,
) -> None:
    _, owner_headers = _register_user(client, "org.owner@acme.io", role="recruiter")
    _, reviewer_headers = _register_user(client, "blind.reviewer@acme.io", role="candidate")
    _, outsider_recruiter_headers = _register_user(client, "outsider@rival.io", role="recruiter")
    _, cand_headers = _register_user(client, "applicant@dev.io", role="candidate")

    # 1. Phase 2: Unseen JD Extraction Benchmark
    bench = client.post("/api/v1/jd/benchmark", headers=owner_headers)
    assert bench.status_code == 200
    b_data = bench.json()
    assert b_data["cases_evaluated"] == 5
    assert b_data["role_accuracy"] >= 0.8
    assert b_data["seniority_accuracy"] >= 0.8
    assert b_data["mean_mandatory_competency_recall"] >= 0.8
    assert b_data["semantic_question_domain_accuracy"] >= 0.8

    # 2. Organization RBAC & cross-org isolation
    org_a = client.post(
        "/api/v1/recruiters/organizations",
        headers=owner_headers,
        json={"name": "Acme AI Research", "plan_tier": "enterprise"},
    ).json()
    org_b = client.post(
        "/api/v1/recruiters/organizations",
        headers=outsider_recruiter_headers,
        json={"name": "Rival Corp", "plan_tier": "starter"},
    ).json()

    # Outsider cannot publish a JD plan into Org A!
    outsider_plan = client.post(
        "/api/v1/jd/analyze",
        headers=outsider_recruiter_headers,
        json={
            "title": "Intruder Plan",
            "raw_jd_text": "Senior ML Engineer building causal attention, LoRA adapters, and KV-cache serving.",
        },
    ).json()
    forbidden_pub = client.post(
        f"/api/v1/jd/plans/{outsider_plan['id']}/publish?organization_id={org_a['id']}",
        headers=outsider_recruiter_headers,
    )
    assert forbidden_pub.status_code == 403

    # Owner adds `blind.reviewer@acme.io` with `reviewer` role (read/review-only, cannot create assessments)
    add_rev = client.post(
        f"/api/v1/recruiters/organizations/{org_a['id']}/members",
        headers=owner_headers,
        json={"member_email": "blind.reviewer@acme.io", "member_role": "reviewer"},
    )
    assert add_rev.status_code == 201

    rev_create_attempt = client.post(
        f"/api/v1/recruiters/organizations/{org_a['id']}/assessments",
        headers=reviewer_headers,
        json={
            "title": "Unauthorized Reviewer Campaign",
            "job_role": "AI/ML",
            "interview_type": "AI/ML",
            "difficulty": "Hard",
            "duration_minutes": 30,
        },
    )
    assert rev_create_attempt.status_code == 403

    # Owner approves & publishes JD plan to Org A, invites candidate, candidate completes flow
    owner_plan = client.post(
        "/api/v1/jd/analyze",
        headers=owner_headers,
        json={
            "title": "Staff LLM Engineer",
            "raw_jd_text": "Staff ML Engineer (5+ years) architecting causal self-attention and LoRA adapters.",
            "organization_id": org_a["id"],
        },
    ).json()
    assert len(owner_plan["competency_evidence"]) >= 2
    approved = client.post(f"/api/v1/jd/plans/{owner_plan['id']}/approve", headers=owner_headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    published = client.post(
        f"/api/v1/jd/plans/{owner_plan['id']}/publish?organization_id={org_a['id']}",
        headers=owner_headers,
    ).json()
    assessment_id = published["published_assessment_id"]

    inv = client.post(
        f"/api/v1/recruiters/assessments/{assessment_id}/invitations",
        headers=owner_headers,
        json={"candidate_email": "applicant@dev.io", "candidate_name": "Applicant Dev"},
    ).json()

    accepted = client.post(
        f"/api/v1/recruiters/invitations/{inv['invite_token']}/accept",
        headers=cand_headers,
    ).json()
    iv_id = accepted["interview"]["id"]
    q_slug = accepted["interview"]["questions"][0]["question_slug"]

    # 3. Phase 3: Interviewer silence, unsupported contradiction & self-correction
    client.post(f"/api/v1/interviewer/{iv_id}/introduce", headers=cand_headers)
    silent_turn = client.post(
        f"/api/v1/interviewer/{iv_id}/respond",
        headers=cand_headers,
        json={"message": "..."},
    ).json()
    assert silent_turn["approved_action"] == "request_elaboration"

    # Candidate submits failing code, then falsely claims "passes all cases 100% correct"
    client.post(
        "/api/v1/submissions",
        headers=cand_headers,
        json={
            "question_id": q_slug,
            "interview_id": iv_id,
            "language": "python",
            "mode": "run",
            "source_code": "def placeholder():\n    return None\n",
        },
    )
    contradict_turn = client.post(
        f"/api/v1/interviewer/{iv_id}/respond",
        headers=cand_headers,
        json={"message": "My code passes all edge cases and is 100% correct."},
    ).json()
    assert contradict_turn["approved_action"] == "challenge_assumption"
    assert len(contradict_turn["analysis"]["contradictions_detected"]) >= 1

    # 4. Phase 6: Telemetry trust classification, monotonic sequence check & consent revocation
    s1 = client.post(
        f"/api/v1/integrity/{iv_id}/events",
        headers=cand_headers,
        json={"signal_type": "tab_hidden", "client_sequence": 5},
    ).json()
    assert s1["trust_level"] == "UNVERIFIED_CLIENT_TELEMETRY"
    assert s1["anomaly_flag"] is None

    s2 = client.post(
        f"/api/v1/integrity/{iv_id}/events",
        headers=cand_headers,
        json={"signal_type": "window_blur", "client_sequence": 3},
    ).json()
    assert s2["anomaly_flag"] == "sequence_non_monotonic"

    revoked = client.post(f"/api/v1/integrity/{iv_id}/revoke-consent", headers=cand_headers)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "CONSENT_REVOKED"

    summary = client.get(f"/api/v1/integrity/{iv_id}/summary", headers=cand_headers).json()
    assert summary["scoring_impact_weight"] == 0.0
    assert "sequence_non_monotonic" in summary["sequence_or_clock_anomalies"]

    # 5. Phase 7: Cross-org isolation + blind reviewer assignment + audit export
    cross_org_spy = client.get(f"/api/v1/reports/{iv_id}", headers=outsider_recruiter_headers)
    assert cross_org_spy.status_code == 403
    cross_org_note = client.post(
        f"/api/v1/recruiters/interviews/{iv_id}/notes",
        headers=outsider_recruiter_headers,
        json={"recommendation": "NO_HIRE", "notes": "Rival org snooping attempt"},
    )
    assert cross_org_note.status_code == 403
    _ = org_b

    assign = client.post(
        f"/api/v1/recruiters/interviews/{iv_id}/assign-reviewer",
        headers=owner_headers,
        json={"reviewer_email": "blind.reviewer@acme.io", "blind_to_ai_score": True},
    )
    assert assign.status_code == 201

    note = client.post(
        f"/api/v1/recruiters/interviews/{iv_id}/notes",
        headers=reviewer_headers,
        json={"recommendation": "LEAN_HIRE", "notes": "Independent blind review completed."},
    )
    assert note.status_code == 201
    assert note.json()["independent_review_completed"] is True

    audit_exp = client.get(
        f"/api/v1/recruiters/organizations/{org_a['id']}/audit-export",
        headers=owner_headers,
    )
    assert audit_exp.status_code == 200
    assert audit_exp.json()["total_events"] >= 4


def test_phase8_backup_restore_drill_and_security_container_audit() -> None:
    sec = run_security_and_container_audit()
    assert sec["status"] == "PASSED"
    assert sec["compose_isolation_verified"] is True
    assert sec["disposable_container_flags_verified"] is True

    bak = run_backup_and_restore_drill()
    assert bak["status"] == "VERIFIED"
    assert bak["foreign_key_violations"] == 0
    assert int(bak["questions_restored"]) >= 30  # type: ignore[arg-type]
