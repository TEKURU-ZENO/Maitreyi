"""
One-Click Founder Demo Bootstrapper & Reset Engine (P0.5 & Phase F):
Seeds an immediately usable Founder Demo account (`founder.demo@maitreyi.ai`) with:
  1. Three completed, evaluated comparative sessions demonstrating MAITREYI's core thesis:
     - Session A: Working code, cannot explain it (CODE_ONLY_UNVERIFIED_REASONING)
     - Session B: Uses AI Coding Agent + defends every architectural decision (AI_FLUENT_ARCHITECT)
     - Session C: Fails v1 on edge case, diagnoses root cause & recovers in v2 (ADAPTIVE / RESILIENT DEBUGGER)
  2. One active live AI/ML Engineering interview (`AIML-002: Causal Scaled Dot-Product Self-Attention`)
  3. One pre-analyzed Staff AI/ML Engineer Job Description Plan
  4. One initialized Multi-File Hybrid RAG Git Repository Workspace
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.integrations.llm.client import get_public_llm_status
from app.modules.assistant.service import (
    AssistantDecisionRequest,
    AssistantQueryRequest,
    decide_agent_suggestion,
    handle_assistant_interaction,
)
from app.modules.auth.models import User
from app.modules.auth.service import build_user_summary
from app.modules.candidates.models import CandidatePreference, CandidateProfile
from app.modules.integrity.service import (
    IntegritySignalInput,
    record_integrity_signal,
)
from app.modules.interviewer.decision_engine import (
    handle_candidate_response,
    introduce_active_question,
)
from app.modules.interviews.models import Interview
from app.modules.interviews.schemas import InterviewConfigurationRequest
from app.modules.interviews.service import create_interview, transition_interview
from app.modules.jd_intelligence.models import JobDescriptionPlan
from app.modules.jd_intelligence.service import (
    JDAnalyzeRequest,
    analyze_job_description,
)
from app.modules.orchestration.state_machine import InterviewState
from app.modules.repo_workspace.models import RepoWorkspaceSession
from app.modules.repo_workspace.service import (
    CreateRepoSessionRequest,
    create_repo_workspace_session,
)
from app.modules.reports.service import generate_or_get_report
from app.modules.submissions.schemas import SubmissionCreateRequest
from app.modules.submissions.service import create_and_execute_submission

DEMO_EMAIL = "founder.demo@maitreyi.ai"
DEMO_PASSWORD = "FounderDemoPassword2026!"

SAMPLE_AIML_JD = """
Founding / Senior AI & ML Systems Engineer — LLM Infrastructure & Evaluation
Mandatory Requirements:
- Deep hands-on experience with Transformer architectures, causal self-attention, KV-cache optimization, and numerical stability in PyTorch/Python.
- Experience building Hybrid RAG pipelines (dense embeddings, BM25, Reciprocal Rank Fusion) and parameter-efficient fine-tuning (LoRA / PEFT).
- Rigorous model evaluation, probability calibration (ECE / Brier), inter-rater reliability, and distributed systems design.
Nice to have:
- Multi-tenant rate limiting, FastAPI / Next.js production telemetry, and security sandboxing.
"""


def bootstrap_founder_demo(db: Session, force_reset: bool = False) -> dict[str, Any]:
    user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if user is not None and force_reset:
        db.delete(user)
        db.commit()
        user = None

    if user is not None and user.role != "candidate":
        user.role = "candidate"
        db.commit()

    if user is None:
        user = User(
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            auth_provider="local_jwt",
            role="candidate",
            email_verified=True,
        )
        db.add(user)
        db.flush()
        db.add(
            CandidateProfile(
                user_id=user.id,
                full_name="Founder Showcase Account",
                target_role="AI/ML",
                experience_level="Senior",
                primary_language="python",
                bio="Pre-seeded Founder Showcase workspace demonstrating Candidate A vs B vs C differentiation, JD Intelligence, and Multi-File Agentic Repo Labs.",
            )
        )
        db.add(
            CandidatePreference(
                user_id=user.id,
                preferred_difficulty="Hard",
                preferred_duration_minutes=45,
                preferred_languages=["python", "javascript"],
            )
        )
        db.commit()
        db.refresh(user)

    existing_interviews = list(
        db.scalars(select(Interview).where(Interview.user_id == user.id).order_by(Interview.created_at.asc())).all()
    )

    showcase_sessions: dict[str, str] = {}

    if len(existing_interviews) < 4:
        # --- 1. Candidate A: Working Code, Cannot Explain It ---
        iv_a = create_interview(
            db,
            user,
            InterviewConfigurationRequest(
                job_role="SDE",
                experience_level="Junior",
                interview_type="DSA",
                difficulty="Easy",
                programming_language="python",
                duration_minutes=15,
                question_slug="two-sum",
            ),
        )
        introduce_active_question(db, user, iv_a.id)
        record_integrity_signal(
            db,
            user,
            iv_a.id,
            IntegritySignalInput(signal_type="large_paste", details={"char_delta": 340}),
        )
        create_and_execute_submission(
            db,
            user,
            SubmissionCreateRequest(
                question_id="two-sum",
                interview_id=iv_a.id,
                language="python",
                mode="submit",
                source_code=(
                    "def two_sum(nums: list[int], target: int) -> list[int]:\n"
                    "    seen = {}\n"
                    "    for idx, val in enumerate(nums):\n"
                    "        diff = target - val\n"
                    "        if diff in seen:\n"
                    "            return [seen[diff], idx]\n"
                    "        seen[val] = idx\n"
                    "    return []\n"
                ),
            ),
        )
        handle_candidate_response(
            db,
            user,
            iv_a.id,
            "I don't know why it works, I just pasted this pattern and it runs in O(1) space.",
        )
        generate_or_get_report(db, user, iv_a.id, regenerate=True)
        showcase_sessions["candidate_a_code_only_interview_id"] = iv_a.id

        # --- 2. Candidate B: Uses AI Agent + Defends Every Architectural Decision ---
        iv_b = create_interview(
            db,
            user,
            InterviewConfigurationRequest(
                job_role="AI/ML",
                experience_level="Senior",
                interview_type="AI/ML",
                difficulty="Medium",
                programming_language="python",
                duration_minutes=30,
                allow_ai_assistant=True,
                question_slug="hybrid-rag-reciprocal-rank-fusion",
            ),
        )
        introduce_active_question(db, user, iv_b.id)
        handle_assistant_interaction(
            db,
            user,
            AssistantQueryRequest(
                question_id="hybrid-rag-reciprocal-rank-fusion",
                interview_id=iv_b.id,
                language="python",
                mode="PLAN",
                prompt="Outline 1-based RRF accumulation and exact tie-breaking without score calibration assumptions.",
                editor_code="def reciprocal_rank_fusion(ranked_lists, k_const, top_n): pass",
            ),
        )
        ag = handle_assistant_interaction(
            db,
            user,
            AssistantQueryRequest(
                question_id="hybrid-rag-reciprocal-rank-fusion",
                interview_id=iv_b.id,
                language="python",
                mode="AGENT",
                prompt="Add complexity guard header to starter scaffold",
                editor_code="def reciprocal_rank_fusion(ranked_lists, k_const, top_n): pass",
            ),
        )
        decide_agent_suggestion(db, user, ag.id, AssistantDecisionRequest(action="ACCEPT"))
        create_and_execute_submission(
            db,
            user,
            SubmissionCreateRequest(
                question_id="hybrid-rag-reciprocal-rank-fusion",
                interview_id=iv_b.id,
                language="python",
                mode="submit",
                source_code=(
                    "from fractions import Fraction\n\n"
                    "def reciprocal_rank_fusion(ranked_lists: list[list[int]], k_const: int, top_n: int) -> list[int]:\n"
                    "    scores: dict[int, Fraction] = {}\n"
                    "    for rlist in ranked_lists:\n"
                    "        for idx, doc_id in enumerate(rlist, start=1):\n"
                    "            scores[doc_id] = scores.get(doc_id, Fraction(0, 1)) + Fraction(1, k_const + idx)\n"
                    "    ordered = sorted(scores.keys(), key=lambda d: (-scores[d], d))\n"
                    "    return ordered[:top_n]\n"
                ),
            ),
        )
        handle_candidate_response(
            db,
            user,
            iv_b.id,
            "I used a hash map accumulating exact Fraction(1, k_const + rank) weights in O(M) accumulation and O(U log U) sorting with O(U) space. RRF avoids uncalibrated cosine-vs-BM25 score drift, while k=60 dampens top-1 rank outliers before cross-encoder reranking.",
        )
        generate_or_get_report(db, user, iv_b.id, regenerate=True)
        showcase_sessions["candidate_b_ai_fluent_interview_id"] = iv_b.id

        # --- 3. Candidate C: Partial Code After Debugging v1->v2 + Strong Root-Cause Reasoning ---
        iv_c = create_interview(
            db,
            user,
            InterviewConfigurationRequest(
                job_role="AI/ML",
                experience_level="Intermediate",
                interview_type="DSA",
                difficulty="Medium",
                programming_language="python",
                duration_minutes=30,
                question_slug="maximum-subarray",
            ),
        )
        introduce_active_question(db, user, iv_c.id)
        create_and_execute_submission(
            db,
            user,
            SubmissionCreateRequest(
                question_id="maximum-subarray",
                interview_id=iv_c.id,
                language="python",
                mode="submit",
                source_code=(
                    "def max_subarray(nums: list[int]) -> int:\n"
                    "    return 0\n"
                ),
            ),
        )
        create_and_execute_submission(
            db,
            user,
            SubmissionCreateRequest(
                question_id="maximum-subarray",
                interview_id=iv_c.id,
                language="python",
                mode="submit",
                source_code=(
                    "def max_subarray(nums: list[int]) -> int:\n"
                    "    cur = best = 0\n"
                    "    for v in nums:\n"
                    "        cur = max(0, cur + v)\n"
                    "        best = max(best, cur)\n"
                    "    return best if best > 0 else nums[0]\n"
                ),
            ),
        )
        handle_candidate_response(
            db,
            user,
            iv_c.id,
            "When I traced v1 and updated v2, positive-sum subarrays passed in O(n) time and O(1) space, while an all-negative array where nums[0] is not the max negative value still fails an off-by-one boundary invariant. Seeding cur = best = nums[0] across nums[1:] fixes that exact Kadane root cause.",
        )
        generate_or_get_report(db, user, iv_c.id, regenerate=True)
        showcase_sessions["candidate_c_debugger_interview_id"] = iv_c.id

        # --- 4. Ready-to-Play Live AI/ML Transformer Attention Session ---
        iv_live = create_interview(
            db,
            user,
            InterviewConfigurationRequest(
                job_role="AI/ML",
                experience_level="Senior",
                interview_type="AI/ML",
                difficulty="Hard",
                programming_language="python",
                duration_minutes=45,
                allow_ai_assistant=True,
                question_slug="causal-scaled-dot-product-attention",
            ),
        )
        transition_interview(db, user, iv_live.id, InterviewState.CODING, "interview.started")
        introduce_active_question(db, user, iv_live.id)
        showcase_sessions["live_aiml_interview_id"] = iv_live.id
    else:
        showcase_sessions = {
            "candidate_a_code_only_interview_id": existing_interviews[0].id,
            "candidate_b_ai_fluent_interview_id": existing_interviews[1].id,
            "candidate_c_debugger_interview_id": existing_interviews[2].id,
            "live_aiml_interview_id": existing_interviews[3].id,
        }

    # Ensure pre-analyzed JD plan & Multi-File Repo Lab exist
    jd_plan = db.scalar(select(JobDescriptionPlan).where(JobDescriptionPlan.user_id == user.id))
    if jd_plan is None:
        jd_dict = analyze_job_description(
            db,
            user,
            JDAnalyzeRequest(
                title="Founding AI/ML Systems Engineer (Auto-Generated Demo Plan)",
                raw_jd_text=SAMPLE_AIML_JD,
            ),
        )
        jd_plan_id = jd_dict["id"]
    else:
        jd_plan_id = jd_plan.id

    repo_sess = db.scalar(select(RepoWorkspaceSession).where(RepoWorkspaceSession.user_id == user.id))
    if repo_sess is None:
        repo_dict = create_repo_workspace_session(
            db,
            user,
            CreateRepoSessionRequest(template_slug="repo-aiml-rag-service"),
        )
        repo_session_id = repo_dict["id"]
    else:
        repo_session_id = repo_sess.id

    access_token = create_access_token(
        subject=user.id,
        email=user.email,
        token_scope="demo_sandbox",
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "demo_isolation_scope": "demo_sandbox",
        "user": build_user_summary(user).model_dump(mode="json"),
        "llm_runtime": get_public_llm_status(),
        "showcase_sessions": showcase_sessions,
        "jd_plan_id": jd_plan_id,
        "repo_workspace_session_id": repo_session_id,
    }
