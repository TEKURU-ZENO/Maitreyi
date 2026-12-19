"""
Question-Specific Technical Reasoning Rubrics (Phase 3):
Derives concrete, verifiable reasoning checkpoints (target complexity, core algorithmic/ML invariants,
and boundary edge cases) for every problem in the 30-question repository.
"""

from dataclasses import asdict, dataclass
from typing import Any

from app.modules.interviewer.context_manager import InterviewerContext

TOPIC_INVARIANT_HINTS: dict[str, list[str]] = {
    "Transformers": ["causal mask", "row-wise max subtraction", "1/sqrt(d) variance scaling", "softmax saturation"],
    "Fine-Tuning": ["low-rank bottleneck A@x", "avoid materializing B@A", "B=0 zero initialization", "alpha/r scaling"],
    "Information Retrieval": ["1-based rank", "1/(k + rank)", "scale invariance", "deterministic tie-break"],
    "LLM Serving": ["paged blocks", "LRU recency update", "prefix eviction", "memory fragmentation"],
    "Model Evaluation": ["binned confidence vs accuracy", "Brier score", "overconfidence gap", "empty bin handling"],
    "Machine Learning": ["log-sum-exp numerical stability", "overflow prevention", "cross-entropy loss"],
    "Distributed Systems": ["clockwise bisect wrap-around", "virtual nodes", "minimal key remapping", "token bucket cap"],
    "Stream Processing": ["event-time watermark", "late-event drop threshold", "tumbling window flush"],
    "Security": ["anti-replay sliding window", "timestamp skew bound", "nonce deduplication"],
    "Networking": ["longest-prefix CIDR mask", "bitwise prefix match", "default route fallback"],
    "Frontend": ["keyed reconciliation", "longest increasing subsequence", "minimal DOM moves"],
}


@dataclass
class QuestionReasoningRubric:
    question_code: str
    question_title: str
    target_time_complexity: str
    target_space_complexity: str
    required_concepts: list[str]
    expected_invariants: list[str]
    critical_edge_cases: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_question_reasoning_rubric(ctx: InterviewerContext) -> QuestionReasoningRubric:
    invariants = list(TOPIC_INVARIANT_HINTS.get(ctx.question_topic, []))
    if not invariants:
        invariants = [
            f"Maintain {s.lower()} invariant across iteration boundaries"
            for s in (ctx.skills or [ctx.question_topic])[:3]
        ]

    edge_cases = [
        "empty or minimum-size boundary inputs",
        "duplicate, tied, or all-negative values",
        "upper-constraint scale / numerical overflow limits",
    ]
    if ctx.constraints:
        edge_cases.insert(0, f"stated constraint boundary ({ctx.constraints[0]})")

    return QuestionReasoningRubric(
        question_code=ctx.question_code,
        question_title=ctx.question_title,
        target_time_complexity=ctx.expected_complexity.get("time", "O(n)"),
        target_space_complexity=ctx.expected_complexity.get("space", "O(n)"),
        required_concepts=list(ctx.skills or [ctx.question_topic]),
        expected_invariants=invariants[:4],
        critical_edge_cases=edge_cases[:4],
    )
