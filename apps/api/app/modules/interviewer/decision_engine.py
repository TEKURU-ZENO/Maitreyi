from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.interviewer.context_manager import build_interviewer_context
from app.modules.interviewer.followup_generator import select_and_generate_probe
from app.modules.interviewer.response_analyzer import (
    CandidateResponseAnalysis,
    analyze_candidate_response,
)
from app.modules.interviews.service import (
    advance_or_skip_question,
    get_owned_interview,
    transition_interview,
)
from app.modules.orchestration.event_store import append_interview_event
from app.modules.orchestration.state_machine import (
    TERMINAL_STATES,
    InterviewState,
    validate_state_transition,
)
from app.modules.transcripts.service import append_transcript_entry

MAX_PROBES_PER_QUESTION = 3


class InterviewerRespondRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=6000)


class InterviewerDecisionOutput(BaseModel):
    """Blueprint Section 3 Module 06 strict interviewer contract."""

    intent: str
    message: str
    difficulty: str
    reasoning_target: str
    recommended_action: str
    approved_action: str
    interview_status: str
    active_question_index: int
    evidence_references: list[str] = Field(default_factory=list)
    followup_quality_score: float = 0.9
    followup_relevance_score: float = 0.9
    ai_attribution: dict = Field(default_factory=dict)
    analysis: CandidateResponseAnalysis | None = None


def introduce_active_question(
    db: Session,
    user: User,
    interview_id: str,
) -> InterviewerDecisionOutput:
    interview = get_owned_interview(db, user, interview_id)
    if interview.status == InterviewState.CREATED.value:
        transition_interview(
            db,
            user,
            interview.id,
            InterviewState.CODING,
            "interview.started",
        )
        db.refresh(interview)

    ctx = build_interviewer_context(db, user, interview)
    intro_msg = (
        f"Welcome to your {ctx.job_role} ({ctx.interview_type}) technical session. "
        f"Let's begin with **{ctx.question_code}: {ctx.question_title}** ({ctx.difficulty} · {ctx.question_topic}). "
        f"Review the problem statement and constraints, share your initial approach if you'd like, "
        f"or implement and run your `{ctx.language}` solution when ready."
    )
    entry = append_transcript_entry(
        db=db,
        interview_id=interview.id,
        speaker="interviewer",
        question_id=ctx.question_id,
        probe_intent="question_introduction",
        content=intro_msg,
        metadata={"reasoning_target": "problem_orientation"},
    )
    append_interview_event(
        db,
        interview.id,
        event_type="question.presented",
        actor="interviewer",
        payload={"question_id": ctx.question_id, "transcript_id": entry.id},
    )
    db.commit()

    return InterviewerDecisionOutput(
        intent="question_introduction",
        message=intro_msg,
        difficulty=ctx.difficulty.lower(),
        reasoning_target="problem_orientation",
        recommended_action="move_to_coding",
        approved_action="move_to_coding",
        interview_status=interview.status,
        active_question_index=interview.active_question_index,
        evidence_references=[entry.id],
        analysis=None,
    )


def handle_candidate_response(
    db: Session,
    user: User,
    interview_id: str,
    candidate_message: str,
) -> InterviewerDecisionOutput:
    interview = get_owned_interview(db, user, interview_id)
    if interview.status in TERMINAL_STATES or interview.status == InterviewState.EXPIRED.value:
        return InterviewerDecisionOutput(
            intent="session_closed",
            message=f"This interview session is already {interview.status} and cannot accept further turns.",
            difficulty="medium",
            reasoning_target="session_lifecycle",
            recommended_action="none",
            approved_action="none",
            interview_status=interview.status,
            active_question_index=interview.active_question_index,
            evidence_references=[],
        )

    ctx = build_interviewer_context(db, user, interview)

    # 1. Persist candidate turn in immutable transcript
    cand_entry = append_transcript_entry(
        db=db,
        interview_id=interview.id,
        speaker="candidate",
        question_id=ctx.question_id,
        submission_id=ctx.latest_submission_id,
        content=candidate_message,
    )

    # 2. Analyze candidate response
    analysis = analyze_candidate_response(
        db=db,
        ctx=ctx,
        candidate_message=candidate_message,
        user_id=user.id,
    )

    evidence_refs = [cand_entry.id]
    if ctx.latest_submission_id:
        evidence_refs.append(ctx.latest_submission_id)

    # 3. Decision Engine recommends next action; Orchestration Engine gates permission!
    total_questions = len(interview.questions)
    has_more_questions = (interview.active_question_index + 1) < total_questions

    enough_probes_completed = (
        ctx.probes_asked_for_question >= MAX_PROBES_PER_QUESTION
        and not analysis.prompt_injection_detected
        and not analysis.requested_clarification
    )
    strong_closure = (
        ctx.latest_verdict == "ACCEPTED"
        and ctx.probes_asked_for_question >= 2
        and analysis.technical_correctness >= 0.75
        and not analysis.detected_misconceptions
    )

    if enough_probes_completed or strong_closure:
        if has_more_questions:
            recommended_action = "advance_next_question"
        else:
            recommended_action = "ready_to_conclude"
    elif analysis.prompt_injection_detected:
        recommended_action = "enforce_boundary_and_await_response"
    elif analysis.requested_clarification:
        recommended_action = "move_to_coding"
    elif analysis.detected_misconceptions or analysis.contradictions_detected or analysis.unsupported_claims:
        recommended_action = "challenge_assumption"
    elif analysis.silence_or_minimal:
        recommended_action = "request_elaboration"
    else:
        recommended_action = "await_response"

    approved_action = recommended_action
    probe_quality = 0.95
    probe_relevance = 0.95
    turn_attribution = analysis.ai_attribution or {}

    if recommended_action == "advance_next_question":
        updated_iv = advance_or_skip_question(db, user, interview.id, skip=False)
        db.refresh(interview)
        next_ctx = build_interviewer_context(db, user, interview)
        msg = (
            f"Solid discussion on {ctx.question_title}. Let's advance to Question "
            f"{interview.active_question_index + 1} of {total_questions}: "
            f"**{next_ctx.question_code}: {next_ctx.question_title}** ({next_ctx.difficulty} · {next_ctx.question_topic}). "
            "Take a moment to review the constraints and begin whenever you're ready."
        )
        intent = "advance_next_question"
        difficulty = next_ctx.difficulty.lower()
        target = "question_transition"
        _ = updated_iv
    elif recommended_action == "ready_to_conclude":
        if validate_state_transition(interview.status, InterviewState.QUESTION_COMPLETED.value):
            transition_interview(
                db,
                user,
                interview.id,
                InterviewState.QUESTION_COMPLETED,
                "interview.questions_discussion_complete",
            )
            db.refresh(interview)
        msg = (
            f"Thank you for walking through the complexity and trade-offs for {ctx.question_title}. "
            "We have covered all scheduled problems for this session—you can make any final code verification "
            "or click **Finish Session** whenever you're ready to generate your evaluation report."
        )
        intent = "ready_to_conclude"
        difficulty = ctx.difficulty.lower()
        target = "interview_wrap_up"
    else:
        if interview.status == InterviewState.CODING.value and validate_state_transition(
            interview.status, InterviewState.DISCUSSION.value
        ) and recommended_action != "move_to_coding":
            transition_interview(
                db,
                user,
                interview.id,
                InterviewState.DISCUSSION,
                "interview.discussion_started",
            )
            db.refresh(interview)
        elif recommended_action == "move_to_coding" and interview.status == InterviewState.DISCUSSION.value:
            transition_interview(
                db,
                user,
                interview.id,
                InterviewState.CODING,
                "interview.coding_resumed",
            )
            db.refresh(interview)

        probe = select_and_generate_probe(db, ctx, analysis, user_id=user.id)
        msg = probe.message
        intent = probe.intent
        difficulty = probe.difficulty
        target = probe.reasoning_target
        probe_quality = probe.quality_score
        probe_relevance = probe.relevance_score
        turn_attribution = probe.ai_attribution or turn_attribution

    ai_entry = append_transcript_entry(
        db=db,
        interview_id=interview.id,
        speaker="interviewer",
        question_id=ctx.question_id,
        submission_id=ctx.latest_submission_id,
        probe_intent=intent,
        content=msg,
        metadata={
            "difficulty": difficulty,
            "reasoning_target": target,
            "recommended_action": recommended_action,
            "approved_action": approved_action,
            "evidence_references": evidence_refs,
            "followup_quality_score": probe_quality,
            "followup_relevance_score": probe_relevance,
            "ai_attribution": turn_attribution,
            "analysis_summary": {
                "technical_correctness": analysis.technical_correctness,
                "completeness": analysis.completeness,
                "misconceptions": analysis.detected_misconceptions,
                "contradictions": analysis.contradictions_detected,
                "concepts": analysis.extracted_concepts,
            },
        },
    )
    append_interview_event(
        db,
        interview.id,
        event_type="interviewer.decision",
        actor="interviewer",
        payload={
            "intent": intent,
            "recommended_action": recommended_action,
            "approved_action": approved_action,
            "transcript_id": ai_entry.id,
            "evidence_references": evidence_refs,
        },
    )
    db.commit()

    return InterviewerDecisionOutput(
        intent=intent,
        message=msg,
        difficulty=difficulty,
        reasoning_target=target,
        recommended_action=recommended_action,
        approved_action=approved_action,
        interview_status=interview.status,
        active_question_index=interview.active_question_index,
        evidence_references=evidence_refs,
        followup_quality_score=probe_quality,
        followup_relevance_score=probe_relevance,
        ai_attribution=turn_attribution,
        analysis=analysis,
    )


def probe_latest_submission(
    db: Session,
    user: User,
    interview_id: str,
) -> InterviewerDecisionOutput:
    """Automatically observes the candidate's latest code execution and issues a contextual technical probe."""
    interview = get_owned_interview(db, user, interview_id)
    ctx = build_interviewer_context(db, user, interview)

    if interview.status == InterviewState.CODING.value and validate_state_transition(
        interview.status, InterviewState.DISCUSSION.value
    ):
        transition_interview(
            db,
            user,
            interview.id,
            InterviewState.DISCUSSION,
            "interview.discussion_started",
        )
        db.refresh(interview)

    probe = select_and_generate_probe(db, ctx, analysis=None, user_id=user.id)
    evidence_refs = [ctx.latest_submission_id] if ctx.latest_submission_id else []

    ai_entry = append_transcript_entry(
        db=db,
        interview_id=interview.id,
        speaker="interviewer",
        question_id=ctx.question_id,
        submission_id=ctx.latest_submission_id,
        probe_intent=probe.intent,
        content=probe.message,
        metadata={
            "difficulty": probe.difficulty,
            "reasoning_target": probe.reasoning_target,
            "evidence_references": evidence_refs,
            "followup_quality_score": probe.quality_score,
            "followup_relevance_score": probe.relevance_score,
            "ai_attribution": probe.ai_attribution,
        },
    )
    append_interview_event(
        db,
        interview.id,
        event_type="interviewer.probe_generated",
        actor="interviewer",
        payload={
            "intent": probe.intent,
            "transcript_id": ai_entry.id,
            "submission_id": ctx.latest_submission_id,
        },
    )
    db.commit()

    return InterviewerDecisionOutput(
        intent=probe.intent,
        message=probe.message,
        difficulty=probe.difficulty,
        reasoning_target=probe.reasoning_target,
        recommended_action="await_response",
        approved_action="await_response",
        interview_status=interview.status,
        active_question_index=interview.active_question_index,
        evidence_references=evidence_refs,
        followup_quality_score=probe.quality_score,
        followup_relevance_score=probe.relevance_score,
        ai_attribution=probe.ai_attribution,
        analysis=None,
    )
