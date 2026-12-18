from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.integrations.llm.client import call_structured_llm
from app.modules.interviewer.context_manager import InterviewerContext
from app.modules.interviewer.response_analyzer import CandidateResponseAnalysis


class GeneratedProbe(BaseModel):
    intent: str
    message: str
    difficulty: str
    reasoning_target: str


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
        "Let's re-examine one assumption in your explanation: {misconception} Can you trace how memory or operation counts actually scale as N grows?",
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


def select_and_generate_probe(
    db: Session,
    ctx: InterviewerContext,
    analysis: CandidateResponseAnalysis | None,
    user_id: str | None = None,
) -> GeneratedProbe:
    asked = set(ctx.asked_intents)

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

        # 2. Candidate asked a valid clarifying question
        if analysis and analysis.requested_clarification:
            c_prev = "; ".join(ctx.constraints[:2]) if ctx.constraints else "standard problem bounds"
            target_t = ctx.expected_complexity.get("time", "O(n)")
            _, tmpl = PROBE_TEMPLATES["answer_clarification"]
            return {
                "intent": "answer_clarification",
                "message": tmpl.format(constraint_preview=c_prev, target_time=target_t),
                "difficulty": ctx.difficulty.lower(),
                "reasoning_target": "requirement_clarification",
            }

        # 3. Candidate expressed being stuck
        if analysis and analysis.uncertainty_detected and "unstick_guidance" not in asked:
            _, tmpl = PROBE_TEMPLATES["unstick_guidance"]
            return {
                "intent": "unstick_guidance",
                "message": tmpl.format(title=ctx.question_title),
                "difficulty": "easy",
                "reasoning_target": "problem_decomposition",
            }

        # 4. Challenge detected technical misconception immediately
        if analysis and analysis.detected_misconceptions and "clarify_misconception" not in asked:
            _, tmpl = PROBE_TEMPLATES["clarify_misconception"]
            return {
                "intent": "clarify_misconception",
                "message": tmpl.format(misconception=analysis.detected_misconceptions[0]),
                "difficulty": "medium",
                "reasoning_target": "misconception_challenge",
            }

        # 5. Failed tests -> debugging probe (without leaking hidden inputs!)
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

        # 6. Suboptimal nested loop complexity -> optimization probe
        exp_time = ctx.expected_complexity.get("time", "O(n)")
        if (
            ctx.code_features.max_loop_depth >= 2
            and "n^2" not in exp_time.lower()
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

        # 7. Curated problem-specific follow-up library (Phase 04 / Module 04 integration)
        for curated in ctx.curated_probes:
            c_intent = str(curated.get("intent", "probe_domain"))
            c_q = str(curated.get("question", "")).strip()
            if c_q and c_intent not in asked:
                return {
                    "intent": c_intent,
                    "message": c_q,
                    "difficulty": "hard" if analysis and analysis.technical_correctness >= 0.8 else "medium",
                    "reasoning_target": c_intent,
                }

        # 8. Standard progressive sequence: complexity -> edge_cases -> tradeoffs -> alternative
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
                    "difficulty": "hard" if fallback_intent == "probe_alternative_solution" else "medium",
                    "reasoning_target": target_dim,
                }

        return {
            "intent": "wrap_up_question",
            "message": f"Thank you—that covers the core design and complexity considerations for {ctx.question_title}.",
            "difficulty": ctx.difficulty.lower(),
            "reasoning_target": "question_synthesis",
        }

    # Never invoke external LLM if prompt injection was flagged
    if analysis and analysis.prompt_injection_detected:
        return GeneratedProbe(**_heuristic_probe())

    baseline = _heuristic_probe()
    system_prompt = (
        "You are MAITREYI, a senior, neutral, rigorous technical interviewer. "
        "Rules: (1) Ask exactly ONE concise, non-leading technical follow-up question. "
        "(2) NEVER disclose complete solutions, code answers, or hidden test cases. "
        "(3) Do not repeat intents already in asked_intents. "
        "Return strict JSON with keys: intent, message, difficulty, reasoning_target."
    )
    user_prompt = (
        f"Problem: {ctx.question_title} ({ctx.question_topic}, target={ctx.expected_complexity})\n"
        f"Already asked intents: {list(asked)}\n"
        f"Latest verdict: {ctx.latest_verdict} ({ctx.passed_count}/{ctx.total_count})\n"
        f"Code features: {ctx.code_features}\n"
        f"Analysis summary: {analysis.model_dump() if analysis else 'post_submission'}\n"
        f"Suggested baseline probe: {baseline}"
    )

    raw = call_structured_llm(
        db=db,
        task_type="followup_generation",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        fallback_builder=lambda: baseline,
        interview_id=ctx.interview_id,
        user_id=user_id,
    )
    return GeneratedProbe(
        intent=str(raw.get("intent") or baseline["intent"]),
        message=str(raw.get("message") or baseline["message"]),
        difficulty=str(raw.get("difficulty") or baseline["difficulty"]),
        reasoning_target=str(raw.get("reasoning_target") or baseline["reasoning_target"]),
    )
