from datetime import datetime
import difflib
from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.llm.client import call_structured_llm, sanitize_untrusted_text
from app.modules.assistant.models import AssistantInteraction
from app.modules.auth.models import User
from app.modules.interviews.service import get_owned_interview
from app.modules.orchestration.event_store import append_interview_event
from app.modules.questions.models import Question, QuestionVersion
from app.modules.submissions.schemas import WorkspaceDraftUpsertRequest
from app.modules.submissions.service import upsert_workspace_draft


class AssistantQueryRequest(BaseModel):
    question_id: str
    interview_id: str | None = None
    language: Literal["python", "javascript", "java", "cpp"] = "python"
    mode: Literal["ASK", "PLAN", "AGENT"] = "ASK"
    prompt: str = Field(..., min_length=2, max_length=4000)
    editor_code: str = Field(default="", max_length=100_000)


class AssistantDecisionRequest(BaseModel):
    action: Literal["ACCEPT", "REJECT", "ROLLBACK"]


class AssistantInteractionResponse(BaseModel):
    id: str
    question_id: str
    interview_id: str | None = None
    language: str
    mode: str
    user_prompt: str
    assistant_response: str
    proposed_code: str | None = None
    diff_unified: str | None = None
    decision: str
    active_editor_code: str | None = None
    created_at: datetime


def _resolve_question(db: Session, identifier: str) -> tuple[Question, QuestionVersion]:
    q = db.scalar(
        select(Question).where(
            (Question.id == identifier)
            | (Question.slug == identifier)
            | (Question.code == identifier),
            Question.is_active.is_(True),
        )
    )
    if q is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    qv = db.scalar(
        select(QuestionVersion).where(
            QuestionVersion.question_id == q.id,
            QuestionVersion.version == q.active_version,
        )
    )
    if qv is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Question version missing.")
    return q, qv


def _serialize_interaction(row: AssistantInteraction, active_code: str | None = None) -> AssistantInteractionResponse:
    return AssistantInteractionResponse(
        id=row.id,
        question_id=row.question_id,
        interview_id=row.interview_id,
        language=row.language,
        mode=row.mode,
        user_prompt=row.user_prompt,
        assistant_response=row.assistant_response,
        proposed_code=row.proposed_code,
        diff_unified=row.diff_unified,
        decision=row.decision,
        active_editor_code=active_code,
        created_at=row.created_at,
    )


def handle_assistant_interaction(
    db: Session,
    user: User,
    payload: AssistantQueryRequest,
) -> AssistantInteractionResponse:
    """
    Phase 09 Controlled AI Coding Assistant:
    - Enforces interview permission boundary (`allow_ai_assistant` must be enabled if inside an interview)
    - Never accesses or reveals hidden test cases or reference solutions
    - ASK: explains concepts, syntax, and error messages
    - PLAN: produces structured decomposition, data structures, and target complexity without solving directly
    - AGENT: proposes a controlled scaffold/modification with unified diff requiring explicit candidate approval
    """
    if payload.interview_id:
        iv = get_owned_interview(db, user, payload.interview_id)
        if not bool((iv.config_snapshot or {}).get("allow_ai_assistant", False)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="AI Coding Assistant is disabled for this unassisted interview session.",
            )

    question, qv = _resolve_question(db, payload.question_id)
    clean_prompt, injection_flag = sanitize_untrusted_text(payload.prompt)

    if injection_flag:
        row = AssistantInteraction(
            user_id=user.id,
            interview_id=payload.interview_id,
            question_id=question.id,
            language=payload.language,
            mode=payload.mode,
            user_prompt=clean_prompt,
            editor_context=payload.editor_code[:10_000],
            assistant_response=(
                "Policy boundary: The coding assistant cannot reveal hidden validation tests "
                "or bypass assessment rules. Ask about language APIs, compiler errors, or design trade-offs."
            ),
            decision="BLOCKED_POLICY",
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return _serialize_interaction(row)

    starter = qv.starter_code.get(payload.language, "")
    current_code = payload.editor_code or starter
    exp_comp = qv.expected_complexity or {"time": "O(n)", "space": "O(n)"}

    if payload.mode == "ASK":
        def _fallback_ask() -> dict[str, Any]:
            return {
                "response": (
                    f"**Concept Guidance ({question.topic}):** For `{qv.entry_function}`, focus on {', '.join(qv.skills or [question.topic])}. "
                    f"Target complexity is `{exp_comp.get('time', 'O(n)')}` time and `{exp_comp.get('space', 'O(n)')}` space. "
                    "Verify how your loop invariant handles empty or single-element boundaries and negative/duplicate values."
                )
            }

        out = call_structured_llm(
            db=db,
            task_type="assistant_ask",
            system_prompt=(
                "You are MAITREYI's ASK-mode coding assistant. Explain concepts, APIs, or compiler errors concisely. "
                "Do NOT write a complete drop-in solution and NEVER invent hidden tests. Return JSON: {\"response\": \"...\"}."
            ),
            user_prompt=f"Question: {question.title} ({question.topic})\nCode:\n{current_code[:3000]}\nPrompt: {clean_prompt}",
            fallback_builder=_fallback_ask,
            interview_id=payload.interview_id,
            user_id=user.id,
        )
        row = AssistantInteraction(
            user_id=user.id,
            interview_id=payload.interview_id,
            question_id=question.id,
            language=payload.language,
            mode="ASK",
            user_prompt=clean_prompt,
            editor_context=current_code[:10_000],
            assistant_response=str(out.get("response") or _fallback_ask()["response"]),
            decision="INFO_ONLY",
        )

    elif payload.mode == "PLAN":
        def _fallback_plan() -> dict[str, Any]:
            c_str = "; ".join(qv.constraints[:2]) if qv.constraints else "stated input bounds"
            return {
                "response": (
                    f"### Structured Approach Plan — {question.title}\n"
                    f"1. **Clarify Constraints:** Account for `{c_str}`.\n"
                    f"2. **Data Structure Selection:** Leverage `{', '.join(qv.skills[:2] or [question.topic])}` to avoid redundant re-scanning.\n"
                    f"3. **Step-by-Step Invariant:** Maintain the running lookup state across a single pass over `{', '.join(qv.parameter_order)}`.\n"
                    f"4. **Target Complexity:** Aim for `{exp_comp.get('time', 'O(n)')}` time and `{exp_comp.get('space', 'O(n)')}` auxiliary space."
                )
            }

        out = call_structured_llm(
            db=db,
            task_type="assistant_plan",
            system_prompt=(
                "You are MAITREYI's PLAN-mode architect. Provide a numbered decomposition, data-structure rationale, "
                "and complexity plan WITHOUT writing full implementation code. Return JSON: {\"response\": \"...\"}."
            ),
            user_prompt=f"Question: {question.title}\nSkills: {qv.skills}\nConstraints: {qv.constraints}\nPrompt: {clean_prompt}",
            fallback_builder=_fallback_plan,
            interview_id=payload.interview_id,
            user_id=user.id,
        )
        row = AssistantInteraction(
            user_id=user.id,
            interview_id=payload.interview_id,
            question_id=question.id,
            language=payload.language,
            mode="PLAN",
            user_prompt=clean_prompt,
            editor_context=current_code[:10_000],
            assistant_response=str(out.get("response") or _fallback_plan()["response"]),
            decision="INFO_ONLY",
        )

    else:  # AGENT mode — controlled code modification with diff preview & explicit candidate approval!
        comment_prefix = "#" if payload.language == "python" else "//"

        def _fallback_agent() -> dict[str, Any]:
            guard_banner = (
                f"{comment_prefix} [MAITREYI AGENT PROPOSAL] Structured guard & invariant scaffold\n"
                f"{comment_prefix} Target Complexity: {exp_comp.get('time', 'O(n)')} time | {exp_comp.get('space', 'O(n)')} space\n"
            )
            if guard_banner.splitlines()[0] not in current_code:
                proposed = guard_banner + current_code
            else:
                proposed = current_code + f"\n{comment_prefix} Verify edge cases for {', '.join(qv.parameter_order)}\n"
            return {
                "response": "Generated a controlled code modification preview. Review the unified diff and explicitly Accept or Reject before applying.",
                "proposed_code": proposed,
            }

        out = call_structured_llm(
            db=db,
            task_type="assistant_agent",
            system_prompt=(
                "You are MAITREYI's controlled AGENT coding assistant. Propose a targeted code refinement "
                "matching the candidate's request while preserving function signature. "
                "Return JSON: {\"response\": \"...\", \"proposed_code\": \"...\"}."
            ),
            user_prompt=(
                f"Language: {payload.language}, Signature: {qv.entry_function}({', '.join(qv.parameter_order)})\n"
                f"Current editor code:\n{current_code}\nCandidate request: {clean_prompt}"
            ),
            fallback_builder=_fallback_agent,
            interview_id=payload.interview_id,
            user_id=user.id,
        )
        fb = _fallback_agent()
        proposed_code = str(out.get("proposed_code") or fb["proposed_code"])
        diff_lines = list(
            difflib.unified_diff(
                current_code.splitlines(keepends=True),
                proposed_code.splitlines(keepends=True),
                fromfile="editor_before",
                tofile="agent_proposed",
            )
        )
        diff_text = "".join(diff_lines) or "--- No textual diff ---"
        row = AssistantInteraction(
            user_id=user.id,
            interview_id=payload.interview_id,
            question_id=question.id,
            language=payload.language,
            mode="AGENT",
            user_prompt=clean_prompt,
            editor_context=current_code[:20_000],
            assistant_response=str(out.get("response") or fb["response"]),
            proposed_code=proposed_code,
            diff_unified=diff_text,
            previous_code_snapshot=current_code,
            decision="PENDING",
        )

    db.add(row)
    db.flush()

    if payload.interview_id:
        append_interview_event(
            db,
            payload.interview_id,
            event_type="assistant.interaction",
            actor="candidate",
            payload={"interaction_id": row.id, "mode": row.mode, "decision": row.decision},
        )

    db.commit()
    db.refresh(row)
    return _serialize_interaction(row)


def decide_agent_suggestion(
    db: Session,
    user: User,
    interaction_id: str,
    payload: AssistantDecisionRequest,
) -> AssistantInteractionResponse:
    row = db.scalar(select(AssistantInteraction).where(AssistantInteraction.id == interaction_id))
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant suggestion not found.")
    if row.mode != "AGENT":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only AGENT suggestions require accept/reject/rollback decisions.")

    active_code: str | None = None
    if payload.action == "ACCEPT":
        if not row.proposed_code:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No proposed code attached.")
        row.decision = "ACCEPTED"
        active_code = row.proposed_code
        upsert_workspace_draft(
            db,
            user,
            WorkspaceDraftUpsertRequest(
                question_id=row.question_id,
                interview_id=row.interview_id,
                language=row.language,  # type: ignore[arg-type]
                source_code=active_code,
            ),
        )
    elif payload.action == "REJECT":
        row.decision = "REJECTED"
        active_code = row.previous_code_snapshot
    elif payload.action == "ROLLBACK":
        if row.decision != "ACCEPTED" or row.previous_code_snapshot is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Can only roll back an accepted suggestion.")
        row.decision = "ROLLED_BACK"
        active_code = row.previous_code_snapshot
        upsert_workspace_draft(
            db,
            user,
            WorkspaceDraftUpsertRequest(
                question_id=row.question_id,
                interview_id=row.interview_id,
                language=row.language,  # type: ignore[arg-type]
                source_code=active_code,
            ),
        )

    if row.interview_id:
        append_interview_event(
            db,
            row.interview_id,
            event_type="assistant.decision_recorded",
            actor="candidate",
            payload={"interaction_id": row.id, "decision": row.decision},
        )

    db.commit()
    db.refresh(row)
    return _serialize_interaction(row, active_code=active_code)


def list_assistant_history(
    db: Session,
    user: User,
    question_id: str | None = None,
    interview_id: str | None = None,
) -> list[AssistantInteractionResponse]:
    stmt = select(AssistantInteraction).where(AssistantInteraction.user_id == user.id)
    if question_id:
        q, _ = _resolve_question(db, question_id)
        stmt = stmt.where(AssistantInteraction.question_id == q.id)
    if interview_id:
        stmt = stmt.where(AssistantInteraction.interview_id == interview_id)
    rows = list(db.scalars(stmt.order_by(AssistantInteraction.created_at.desc()).limit(50)).all())
    return [_serialize_interaction(r) for r in rows]
