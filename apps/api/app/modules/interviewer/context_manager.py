import ast
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.interviews.models import Interview
from app.modules.questions.models import Question, QuestionVersion
from app.modules.submissions.models import Submission, WorkspaceDraft
from app.modules.transcripts.models import TranscriptEntry


@dataclass
class CodeStructuralFeatures:
    language: str
    line_count: int = 0
    max_loop_depth: int = 0
    uses_hash_structure: bool = False
    uses_stack_or_queue: bool = False
    uses_sorting: bool = False
    uses_recursion: bool = False
    uses_binary_search_pattern: bool = False
    estimated_time_complexity: str = "unknown"


@dataclass
class InterviewerContext:
    interview_id: str
    interview_status: str
    job_role: str
    experience_level: str
    interview_type: str
    difficulty: str
    language: str
    question_id: str
    question_code: str
    question_slug: str
    question_title: str
    question_topic: str
    expected_complexity: dict[str, str]
    constraints: list[str]
    skills: list[str]
    curated_probes: list[dict[str, Any]]
    latest_code: str
    code_features: CodeStructuralFeatures
    latest_submission_id: str | None
    latest_verdict: str | None
    passed_count: int
    total_count: int
    hidden_failed_count: int
    asked_intents: list[str] = field(default_factory=list)
    probes_asked_for_question: int = 0
    conversation_summary: str = ""
    recent_turns: list[dict[str, Any]] = field(default_factory=list)


def analyze_code_structure(language: str, code: str, entry_function: str = "") -> CodeStructuralFeatures:
    lines = [ln for ln in code.splitlines() if ln.strip() and not ln.strip().startswith(("#", "//"))]
    features = CodeStructuralFeatures(language=language, line_count=len(lines))
    if not lines:
        return features

    lowered = code.lower()
    if any(tok in lowered for tok in ("dict(", "set(", "{}", "new map", "new set", "hashmap", "hashset", "unordered_map", "unordered_set", "seen[")):
        features.uses_hash_structure = True
    if any(tok in lowered for tok in (".append(", ".pop(", "deque", "stack", "queue", "priorityqueue", "heapq")):
        features.uses_stack_or_queue = True
    if any(tok in lowered for tok in (".sort(", "sorted(", "arrays.sort", "std::sort")):
        features.uses_sorting = True
    if any(tok in lowered for tok in ("// 2", ">> 1", "mid =", "mid=", "bisect")):
        features.uses_binary_search_pattern = True

    if language == "python":
        try:
            tree = ast.parse(code)

            def _loop_depth(node: ast.AST, depth: int = 0) -> int:
                is_loop = isinstance(node, (ast.For, ast.While))
                cur = depth + (1 if is_loop else 0)
                best = cur
                for child in ast.iter_child_nodes(node):
                    best = max(best, _loop_depth(child, cur))
                return best

            features.max_loop_depth = _loop_depth(tree, 0)
            if entry_function:
                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef) and node.name == entry_function:
                        for sub in ast.walk(node):
                            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == entry_function:
                                features.uses_recursion = True
        except SyntaxError:
            pass
    else:
        loop_tokens = lowered.count("for ") + lowered.count("for(") + lowered.count("while ") + lowered.count("while(")
        features.max_loop_depth = min(loop_tokens, 3)

    if features.max_loop_depth >= 2 and not features.uses_binary_search_pattern:
        features.estimated_time_complexity = f"O(n^{features.max_loop_depth})"
    elif features.uses_sorting and features.max_loop_depth <= 1:
        features.estimated_time_complexity = "O(n log n)"
    elif features.uses_binary_search_pattern and features.max_loop_depth == 1:
        features.estimated_time_complexity = "O(log n)"
    elif features.max_loop_depth == 1:
        features.estimated_time_complexity = "O(n)"
    else:
        features.estimated_time_complexity = "O(1)"

    return features


def build_interviewer_context(
    db: Session,
    user: User,
    interview: Interview,
    max_recent_turns: int = 8,
) -> InterviewerContext:
    cfg = interview.config_snapshot or {}
    lang = str(cfg.get("programming_language", "python"))
    questions = list(interview.questions)
    q_idx = min(max(interview.active_question_index, 0), max(len(questions) - 1, 0))
    active_iq = questions[q_idx]

    question = db.scalar(select(Question).where(Question.id == active_iq.question_id))
    qv = db.scalar(select(QuestionVersion).where(QuestionVersion.id == active_iq.question_version_id))
    if question is None or qv is None:
        raise ValueError("Active interview question metadata missing.")

    latest_sub = db.scalar(
        select(Submission)
        .where(
            Submission.interview_id == interview.id,
            Submission.question_id == question.id,
        )
        .order_by(Submission.version_number.desc())
        .limit(1)
    )
    draft = db.scalar(
        select(WorkspaceDraft).where(
            WorkspaceDraft.user_id == user.id,
            WorkspaceDraft.question_id == question.id,
            WorkspaceDraft.language == lang,
            WorkspaceDraft.interview_scope == interview.id,
        )
    )
    latest_code = (
        latest_sub.source_code
        if latest_sub is not None
        else (draft.source_code if draft is not None else (qv.starter_code.get(lang, "")))
    )
    code_features = analyze_code_structure(lang, latest_code, entry_function=qv.entry_function)

    verdict = None
    passed_count = 0
    total_count = 0
    hidden_failed = 0
    if latest_sub and latest_sub.execution_result:
        er = latest_sub.execution_result
        verdict = er.verdict
        passed_count = er.passed_count
        total_count = er.total_count
        hidden_failed = max(0, er.hidden_total_count - er.hidden_passed_count)

    all_turns = list(
        db.scalars(
            select(TranscriptEntry)
            .where(
                TranscriptEntry.interview_id == interview.id,
                TranscriptEntry.question_id == question.id,
            )
            .order_by(TranscriptEntry.sequence.asc())
        ).all()
    )

    asked_intents = [
        t.probe_intent
        for t in all_turns
        if t.speaker == "interviewer" and t.probe_intent and t.probe_intent != "question_introduction"
    ]

    # Rolling window truncation + older context summary (Phase 4.2)
    older_turns = all_turns[:-max_recent_turns] if len(all_turns) > max_recent_turns else []
    recent = all_turns[-max_recent_turns:]
    summary_parts = [
        f"[{t.speaker}] {t.content[:100]}" for t in older_turns if t.speaker in {"interviewer", "candidate"}
    ]
    conversation_summary = " | ".join(summary_parts)[:1200]

    recent_serialized = [
        {
            "id": t.id,
            "sequence": t.sequence,
            "speaker": t.speaker,
            "probe_intent": t.probe_intent,
            "content": t.content[:1000],
        }
        for t in recent
    ]

    return InterviewerContext(
        interview_id=interview.id,
        interview_status=interview.status,
        job_role=str(cfg.get("job_role", "SDE")),
        experience_level=str(cfg.get("experience_level", "Fresher")),
        interview_type=str(cfg.get("interview_type", "DSA")),
        difficulty=question.difficulty,
        language=lang,
        question_id=question.id,
        question_code=question.code,
        question_slug=question.slug,
        question_title=question.title,
        question_topic=question.topic,
        expected_complexity=qv.expected_complexity or {"time": "O(n)", "space": "O(n)"},
        constraints=qv.constraints or [],
        skills=qv.skills or [],
        curated_probes=qv.followup_probes or [],
        latest_code=latest_code[:6000],
        code_features=code_features,
        latest_submission_id=latest_sub.id if latest_sub else None,
        latest_verdict=verdict,
        passed_count=passed_count,
        total_count=total_count,
        hidden_failed_count=hidden_failed,
        asked_intents=asked_intents,
        probes_asked_for_question=len(asked_intents),
        conversation_summary=conversation_summary,
        recent_turns=recent_serialized,
    )
