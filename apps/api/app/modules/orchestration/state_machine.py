from enum import StrEnum


class InterviewState(StrEnum):
    CREATED = "CREATED"
    INITIALIZING = "INITIALIZING"
    QUESTION_INITIALIZING = "QUESTION_INITIALIZING"
    INTERVIEW_ACTIVE = "INTERVIEW_ACTIVE"
    CODING = "CODING"
    DISCUSSION = "DISCUSSION"
    QUESTION_COMPLETED = "QUESTION_COMPLETED"
    EVALUATING = "EVALUATING"
    COMPLETED = "COMPLETED"
    PAUSED = "PAUSED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


TERMINAL_STATES: set[str] = {
    InterviewState.COMPLETED.value,
    InterviewState.CANCELLED.value,
    InterviewState.FAILED.value,
}


PERMITTED_TRANSITIONS: dict[InterviewState, set[InterviewState]] = {
    InterviewState.CREATED: {
        InterviewState.INITIALIZING,
        InterviewState.QUESTION_INITIALIZING,
        InterviewState.INTERVIEW_ACTIVE,
        InterviewState.CODING,
        InterviewState.DISCUSSION,
        InterviewState.CANCELLED,
        InterviewState.FAILED,
    },
    InterviewState.INITIALIZING: {
        InterviewState.QUESTION_INITIALIZING,
        InterviewState.INTERVIEW_ACTIVE,
        InterviewState.CODING,
        InterviewState.DISCUSSION,
        InterviewState.CANCELLED,
        InterviewState.FAILED,
    },
    InterviewState.QUESTION_INITIALIZING: {
        InterviewState.INTERVIEW_ACTIVE,
        InterviewState.CODING,
        InterviewState.DISCUSSION,
        InterviewState.PAUSED,
        InterviewState.EXPIRED,
        InterviewState.CANCELLED,
        InterviewState.FAILED,
    },
    InterviewState.INTERVIEW_ACTIVE: {
        InterviewState.QUESTION_INITIALIZING,
        InterviewState.CODING,
        InterviewState.DISCUSSION,
        InterviewState.QUESTION_COMPLETED,
        InterviewState.PAUSED,
        InterviewState.EVALUATING,
        InterviewState.EXPIRED,
        InterviewState.CANCELLED,
        InterviewState.FAILED,
    },
    InterviewState.CODING: {
        InterviewState.DISCUSSION,
        InterviewState.QUESTION_COMPLETED,
        InterviewState.PAUSED,
        InterviewState.EVALUATING,
        InterviewState.EXPIRED,
        InterviewState.CANCELLED,
        InterviewState.FAILED,
    },
    InterviewState.DISCUSSION: {
        InterviewState.CODING,
        InterviewState.QUESTION_COMPLETED,
        InterviewState.PAUSED,
        InterviewState.EVALUATING,
        InterviewState.EXPIRED,
        InterviewState.CANCELLED,
        InterviewState.FAILED,
    },
    InterviewState.QUESTION_COMPLETED: {
        InterviewState.QUESTION_INITIALIZING,
        InterviewState.CODING,
        InterviewState.DISCUSSION,
        InterviewState.EVALUATING,
        InterviewState.COMPLETED,
        InterviewState.EXPIRED,
        InterviewState.CANCELLED,
    },
    InterviewState.PAUSED: {
        InterviewState.INTERVIEW_ACTIVE,
        InterviewState.CODING,
        InterviewState.DISCUSSION,
        InterviewState.EVALUATING,
        InterviewState.CANCELLED,
        InterviewState.EXPIRED,
    },
    InterviewState.EVALUATING: {
        InterviewState.COMPLETED,
        InterviewState.FAILED,
    },
    InterviewState.EXPIRED: {
        InterviewState.EVALUATING,
        InterviewState.COMPLETED,
    },
    InterviewState.COMPLETED: set(),
    InterviewState.CANCELLED: set(),
    InterviewState.FAILED: set(),
}


def validate_state_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    try:
        cur_state = InterviewState(current)
        tgt_state = InterviewState(target)
    except ValueError:
        return False
    return tgt_state in PERMITTED_TRANSITIONS.get(cur_state, set())
