RUBRIC_VERSION = "2.0"
EVALUATOR_VERSION = "2.0"

DIMENSIONS = (
    "functional_correctness",
    "problem_solving",
    "algorithmic_efficiency",
    "technical_understanding",
    "code_quality",
    "communication",
)

DEFAULT_WEIGHTS: dict[str, float] = {
    "functional_correctness": 0.35,
    "problem_solving": 0.20,
    "algorithmic_efficiency": 0.15,
    "technical_understanding": 0.15,
    "code_quality": 0.10,
    "communication": 0.05,
}

ROLE_WEIGHT_OVERRIDES: dict[str, dict[str, float]] = {
    "SDE": DEFAULT_WEIGHTS,
    "Backend": {
        "functional_correctness": 0.32,
        "problem_solving": 0.20,
        "algorithmic_efficiency": 0.18,
        "technical_understanding": 0.15,
        "code_quality": 0.10,
        "communication": 0.05,
    },
    "Frontend": {
        "functional_correctness": 0.34,
        "problem_solving": 0.20,
        "algorithmic_efficiency": 0.12,
        "technical_understanding": 0.14,
        "code_quality": 0.13,
        "communication": 0.07,
    },
    "AI/ML": {
        "functional_correctness": 0.30,
        "problem_solving": 0.22,
        "algorithmic_efficiency": 0.18,
        "technical_understanding": 0.18,
        "code_quality": 0.07,
        "communication": 0.05,
    },
    "System Design": {
        "functional_correctness": 0.25,
        "problem_solving": 0.25,
        "algorithmic_efficiency": 0.15,
        "technical_understanding": 0.20,
        "code_quality": 0.05,
        "communication": 0.10,
    },
}


def resolve_rubric_weights(job_role: str, interview_type: str, custom_rubric: dict | None = None) -> dict[str, float]:
    if custom_rubric and all(k in custom_rubric for k in DIMENSIONS):
        total = sum(float(custom_rubric[k]) for k in DIMENSIONS)
        if total > 0:
            return {k: round(float(custom_rubric[k]) / total, 4) for k in DIMENSIONS}
    if interview_type in ROLE_WEIGHT_OVERRIDES:
        return dict(ROLE_WEIGHT_OVERRIDES[interview_type])
    return dict(ROLE_WEIGHT_OVERRIDES.get(job_role, DEFAULT_WEIGHTS))
