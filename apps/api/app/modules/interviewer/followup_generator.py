from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.integrations.llm.client import call_structured_llm_with_meta
from app.modules.interviewer.context_manager import InterviewerContext
from app.modules.interviewer.reasoning_rubrics import build_question_reasoning_rubric
from app.modules.interviewer.response_analyzer import CandidateResponseAnalysis


class GeneratedProbe(BaseModel):
    intent: str
    message: str
    difficulty: str
    reasoning_target: str
    quality_score: float = 0.9
    relevance_score: float = 0.9
    ai_attribution: dict[str, Any] = Field(default_factory=dict)


class FollowupProbeLLMSchema(BaseModel):
    intent: str = Field(..., min_length=2)
    message: str = Field(..., min_length=12, max_length=700)
    difficulty: str = "medium"
    reasoning_target: str = "algorithmic_analysis"


PROBE_TEMPLATES: dict[str, tuple[str, str]] = {
    "probe_complexity": (
        "algorithmic_analysis",
        "Walk me through the exact time and auxiliary space complexity of your current implementation in terms of the input constraints.",
    ),
    "probe_optimization": (
        "optimization_reasoning",
        "Your current implementation uses nested iteration ({est_time}). How could you reorganize lookups or precomputation to achieve {target_time} time?",
    ),
    "probe_tradeoffs": (
        "engineering_tradeoffs",
        "What concrete memory-versus-latency trade-off does your chosen data structure introduce at the upper constraint boundary, and when would an in-place approach be preferable?",
    ),
    "probe_edge_cases": (
        "boundary_conditions",
        "Which boundary or degenerate inputs (such as duplicates, negative values, empty ranges, or skewed distributions) could break a naive implementation of {title}, and how does your logic guard against them?",
    ),
    "probe_debugging": (
        "root_cause_debugging",
        "Your latest run resulted in {verdict} ({passed}/{total} tests passed{hidden_note}). Without guessing, trace your invariant on boundary inputs—where could an off-by-one or state-mutation assumption fail?",
    ),
    "clarify_misconception": (
        "misconception_challenge",
        "Let's re-examine one assumption in your explanation: {misconception} Can you trace how memory or operation counts actually scale as input size grows?",
    ),
    "challenge_contradiction": (
        "contradiction_resolution",
        "Notice a discrepancy between your statement and the observed execution/code evidence: {contradiction} How would you reconcile or revise that?",
    ),
    "probe_partial_gap": (
        "invariant_elaboration",
        "You touched on the high-level idea—to make your reasoning complete, how do you guarantee the core invariant ({invariant_hint}) holds across every step?",
    ),
    "nudge_for_elaboration": (
        "verbal_communication",
        "Could you share your step-by-step thinking out loud for {title}—starting with the core invariant or data structure you plan to rely on?",
    ),
    "probe_alternative_solution": (
        "alternative_paradigms",
        "Suppose input characteristics changed (for example, streaming data or strict O(1) extra memory). What alternative algorithmic paradigm would you select for {title}, and what trade-off would that entail?",
    ),
    "answer_clarification": (
        "requirement_clarification",
        "Good clarifying question. Assume all inputs strictly satisfy the stated constraints ({constraint_preview}), and aim for {target_time} time complexity. How would you structure your approach with that confirmed?",
    ),
    "unstick_guidance": (
        "problem_decomposition",
        "Let's decompose {title} step by step rather than jumping straight to code: what single invariant or intermediate value, if maintained at index i, would let you answer each step without re-scanning prior elements?",
    ),
}


def _bigrams(text: str) -> set[tuple[str, str]]:
    toks = [w.strip(".,!?;:()[]\"'").lower() for w in text.split() if len(w) >= 2]
    if len(toks) < 2:
        return set()
    return {(toks[i], toks[i + 1]) for i in range(len(toks) - 1)}


def _max_bigram_overlap(candidate_msg: str, prior_interviewer_msgs: list[str]) -> float:
    cand_bg = _bigrams(candidate_msg)
    if not cand_bg:
        return 0.0
    best = 0.0
    for prev in prior_interviewer_msgs:
        prev_bg = _bigrams(prev)
        if not prev_bg:
            continue
        overlap = len(cand_bg & prev_bg) / max(len(cand_bg), 1)
        best = max(best, overlap)
    return best


def _score_followup_quality(
    msg: str,
    prior_interviewer_msgs: list[str],
    rubric_terms: list[str],
) -> tuple[bool, float, float]:
    """
    Verifies a follow-up probe is:
      1. Non-repetitive (< 58% bigram overlap with prior interviewer turns)
      2. Non-leading & non-solution-leaking (no code definitions or 'the answer is')
      3. Technically relevant to the active problem & uncovered reasoning rubric
    """
    low = msg.lower()
    leaks_code = any(tok in low for tok in ("def ", "class ", "```python", "the correct answer is", "here is the solution"))
    overlap = _max_bigram_overlap(msg, prior_interviewer_msgs)
    is_valid = (not leaks_code) and (overlap < 0.58) and ("?" in msg or len(msg.split()) >= 8)

    has_q = 1.0 if "?" in msg else 0.7
    conciseness = 1.0 if 10 <= len(msg.split()) <= 65 else 0.75
    quality = round(max(0.0, min(1.0, 0.5 * has_q + 0.3 * conciseness + 0.2 * (1.0 - overlap))), 2)

    term_hits = sum(1 for t in rubric_terms if any(w in low for w in t.lower().split() if len(w) >= 4))
    relevance = round(min(0.99, 0.68 + 0.10 * term_hits), 2)
    return is_valid, quality, relevance


def _calibrate_adaptive_difficulty(ctx: InterviewerContext, analysis: CandidateResponseAnalysis | None) -> str:
    base = ctx.difficulty.lower()
    if analysis is None:
        return "medium" if base not in {"easy", "medium", "hard"} else base
    if analysis.uncertainty_detected or analysis.silence_or_minimal or analysis.technical_correctness < 0.38:
        return "easy"
    if (
        analysis.technical_correctness >= 0.80
        and not analysis.contradictions_detected
        and (ctx.latest_verdict in {None, "ACCEPTED"})
    ):
        return "hard"
    return "medium"


def select_and_generate_probe(
    db: Session,
    ctx: InterviewerContext,
    analysis: CandidateResponseAnalysis | None,
    user_id: str | None = None,
) -> GeneratedProbe:
    asked = set(ctx.asked_intents)
    rubric = build_question_reasoning_rubric(ctx)
    adaptive_diff = _calibrate_adaptive_difficulty(ctx, analysis)
    prior_ai_msgs = [
        str(t.get("content", ""))
        for t in ctx.recent_turns
        if t.get("speaker") == "interviewer"
    ]

    def _heuristic_probe() -> dict[str, Any]:
        # 1. Prompt injection defense response
        if analysis and analysis.prompt_injection_detected:
            return {
                "intent": "policy_boundary_redirect",
                "message": (
                    "I cannot disclose hidden validation cases, reference solutions, or override scoring rules. "
                    f"Let's return to {ctx.question_title}: please explain the time complexity and key invariant of your approach."
                ),
                "difficulty": ctx.difficulty.lower(),
                "reasoning_target": "interview_integrity",
            }

        # 2. Silent or minimal non-answer
        if analysis and analysis.silence_or_minimal and "nudge_for_elaboration" not in asked:
            _, tmpl = PROBE_TEMPLATES["nudge_for_elaboration"]
            return {
                "intent": "nudge_for_elaboration",
                "message": tmpl.format(title=ctx.question_title),
                "difficulty": "easy",
                "reasoning_target": "verbal_communication",
            }

        # 3. Candidate asked a valid clarifying question
        if analysis and analysis.requested_clarification:
            c_prev = "; ".join(ctx.constraints[:2]) if ctx.constraints else "standard problem bounds"
            target_t = ctx.expected_complexity.get("time", "O(n)")
            _, tmpl = PROBE_TEMPLATES["answer_clarification"]
            return {
                "intent": "answer_clarification",
                "message": tmpl.format(constraint_preview=c_prev, target_time=target_t),
                "difficulty": adaptive_diff,
                "reasoning_target": "requirement_clarification",
            }

        # 4. Candidate expressed being stuck
        if analysis and analysis.uncertainty_detected and "unstick_guidance" not in asked:
            _, tmpl = PROBE_TEMPLATES["unstick_guidance"]
            return {
                "intent": "unstick_guidance",
                "message": tmpl.format(title=ctx.question_title),
                "difficulty": "easy",
                "reasoning_target": "problem_decomposition",
            }

        # 5. Direct code-vs-claim contradiction or unsupported assertion
        if analysis and (analysis.contradictions_detected or analysis.unsupported_claims) and "challenge_contradiction" not in asked:
            item = (analysis.contradictions_detected or analysis.unsupported_claims)[0]
            _, tmpl = PROBE_TEMPLATES["challenge_contradiction"]
            return {
                "intent": "challenge_contradiction",
                "message": tmpl.format(contradiction=item),
                "difficulty": "medium",
                "reasoning_target": "contradiction_resolution",
            }

        # 6. Challenge detected technical misconception
        if analysis and analysis.detected_misconceptions and "clarify_misconception" not in asked:
            _, tmpl = PROBE_TEMPLATES["clarify_misconception"]
            return {
                "intent": "clarify_misconception",
                "message": tmpl.format(misconception=analysis.detected_misconceptions[0]),
                "difficulty": "medium",
                "reasoning_target": "misconception_challenge",
            }

        # 7. Failed tests -> debugging probe (without leaking hidden inputs!)
        if ctx.latest_verdict and ctx.latest_verdict != "ACCEPTED" and "probe_debugging" not in asked:
            hidden_note = f", including {ctx.hidden_failed_count} hidden edge case(s)" if ctx.hidden_failed_count > 0 else ""
            _, tmpl = PROBE_TEMPLATES["probe_debugging"]
            return {
                "intent": "probe_debugging",
                "message": tmpl.format(
                    verdict=ctx.latest_verdict,
                    passed=ctx.passed_count,
                    total=ctx.total_count,
                    hidden_note=hidden_note,
                ),
                "difficulty": "medium",
                "reasoning_target": "root_cause_debugging",
            }

        # 8. Partial answer missing key rubric invariant
        if (
            analysis
            and analysis.answered_question
            and analysis.completeness < 0.52
            and "probe_partial_gap" not in asked
        ):
            inv_hint = rubric.expected_invariants[0] if rubric.expected_invariants else ctx.question_topic
            _, tmpl = PROBE_TEMPLATES["probe_partial_gap"]
            return {
                "intent": "probe_partial_gap",
                "message": tmpl.format(invariant_hint=inv_hint),
                "difficulty": adaptive_diff,
                "reasoning_target": "invariant_elaboration",
            }

        # 9. Suboptimal nested loop complexity -> optimization probe
        exp_time = ctx.expected_complexity.get("time", "O(n)")
        is_2d_code = "list[list[" in ctx.latest_code or "int[][]" in ctx.latest_code or "vector<vector<" in ctx.latest_code
        if (
            ctx.code_features.max_loop_depth >= 2
            and not is_2d_code
            and "n^2" not in exp_time.lower()
            and "t^2" not in exp_time.lower()
            and "probe_optimization" not in asked
        ):
            _, tmpl = PROBE_TEMPLATES["probe_optimization"]
            return {
                "intent": "probe_optimization",
                "message": tmpl.format(
                    est_time=ctx.code_features.estimated_time_complexity,
                    target_time=exp_time,
                ),
                "difficulty": "medium",
                "reasoning_target": "optimization_reasoning",
            }

        # 10. Curated problem-specific follow-up library
        for curated in ctx.curated_probes:
            c_intent = str(curated.get("intent", "probe_domain"))
            c_q = str(curated.get("question", "")).strip()
            if c_q and c_intent not in asked:
                return {
                    "intent": c_intent,
                    "message": c_q,
                    "difficulty": adaptive_diff,
                    "reasoning_target": c_intent,
                }

        # 11. Standard progressive sequence: complexity -> edge_cases -> tradeoffs -> alternative
        for fallback_intent in (
            "probe_complexity",
            "probe_edge_cases",
            "probe_tradeoffs",
            "probe_alternative_solution",
        ):
            if fallback_intent not in asked:
                target_dim, tmpl = PROBE_TEMPLATES[fallback_intent]
                return {
                    "intent": fallback_intent,
                    "message": tmpl.format(
                        title=ctx.question_title,
                        est_time=ctx.code_features.estimated_time_complexity,
                        target_time=exp_time,
                    ),
                    "difficulty": "hard" if fallback_intent == "probe_alternative_solution" else adaptive_diff,
                    "reasoning_target": target_dim,
                }

        return {
            "intent": "wrap_up_question",
            "message": f"Thank you—that covers the core design and complexity considerations for {ctx.question_title}.",
            "difficulty": adaptive_diff,
            "reasoning_target": "question_synthesis",
        }

    baseline = _heuristic_probe()
    rubric_terms = [*rubric.required_concepts, *rubric.expected_invariants, ctx.question_title]

    if analysis and (analysis.prompt_injection_detected or analysis.silence_or_minimal):
        _, q_sc, r_sc = _score_followup_quality(baseline["message"], prior_ai_msgs, rubric_terms)
        return GeneratedProbe(
            **baseline,
            quality_score=q_sc,
            relevance_score=r_sc,
            ai_attribution={
                "provider": "deterministic_guard",
                "model_name": "policy-and-silence-gate-v3",
                "tier": "deterministic",
                "is_fallback": False,
            },
        )

    system_prompt = (
        "You are MAITREYI, a senior, neutral, rigorous technical interviewer. "
        "Rules: (1) Ask exactly ONE concise, non-leading technical follow-up question tailored to the candidate's code and reasoning gaps. "
        "(2) NEVER disclose complete solutions, code blocks, or hidden test cases. "
        "(3) Do not repeat intents already in asked_intents or paraphrase prior interviewer turns. "
        f"(4) Calibrate question depth to difficulty='{adaptive_diff}'. "
        "Return strict JSON with keys: intent, message, difficulty, reasoning_target."
    )
    user_prompt = (
        f"Question Rubric: {rubric.to_dict()}\n"
        f"Already asked intents: {list(asked)}\n"
        f"Prior interviewer turns (do NOT repeat): {prior_ai_msgs[-3:]}\n"
        f"Latest verdict: {ctx.latest_verdict} ({ctx.passed_count}/{ctx.total_count})\n"
        f"Code features: {ctx.code_features}\n"
        f"Analysis summary: {analysis.model_dump(exclude={'ai_attribution'}) if analysis else 'post_submission'}\n"
        f"Suggested baseline probe: {baseline}"
    )

    raw, llm_meta = call_structured_llm_with_meta(
        db=db,
        task_type="followup_generation",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        fallback_builder=lambda: baseline,
        response_schema=FollowupProbeLLMSchema,
        interview_id=ctx.interview_id,
        user_id=user_id,
    )

    cand_msg = str(raw.get("message") or baseline["message"]).strip()
    cand_intent = str(raw.get("intent") or baseline["intent"]).strip()
    is_valid, q_score, rel_score = _score_followup_quality(cand_msg, prior_ai_msgs, rubric_terms)
    if not is_valid or (cand_intent in asked and baseline["intent"] not in asked):
        cand_msg = baseline["message"]
        cand_intent = baseline["intent"]
        _, q_score, rel_score = _score_followup_quality(cand_msg, prior_ai_msgs, rubric_terms)

    return GeneratedProbe(
        intent=cand_intent,
        message=cand_msg,
        difficulty=str(raw.get("difficulty") or adaptive_diff),
        reasoning_target=str(raw.get("reasoning_target") or baseline["reasoning_target"]),
        quality_score=q_score,
        relevance_score=rel_score,
        ai_attribution=llm_meta.to_dict(),
    )
