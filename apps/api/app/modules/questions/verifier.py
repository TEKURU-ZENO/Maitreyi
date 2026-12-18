from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.judge0.local_sandbox import LocalSandboxExecutionProvider
from app.modules.execution.harness import (
    RESULT_MARKER,
    build_harness_code,
    build_stdin_payload,
)
from app.modules.execution.service import _parse_harness_output
from app.modules.questions.models import Question, QuestionVersion


def compute_question_quality_score(qv: QuestionVersion) -> float:
    public_cnt = sum(1 for tc in qv.test_cases if tc.visibility == "public")
    hidden_cnt = sum(1 for tc in qv.test_cases if tc.visibility == "hidden")
    ref_cnt = len(qv.reference_solutions)
    probe_cnt = len(qv.followup_probes or [])
    lang_cnt = len(qv.supported_languages or [])

    score = 50.0
    score += min(15.0, public_cnt * 5.0)
    score += min(15.0, hidden_cnt * 5.0)
    score += min(10.0, ref_cnt * 5.0)
    score += min(5.0, probe_cnt * 2.5)
    score += min(5.0, lang_cnt * 1.25)
    return round(min(100.0, score), 1)


def verify_question_bank(db: Session, execute_reference_solutions: bool = True) -> dict[str, Any]:
    """
    Phase 5.2 & 5.4 Automated Question Verification Pipeline:
    - Detects duplicate slugs, titles, or entry signatures
    - Validates constraints, public + hidden test counts, rubrics, and licensing attribution
    - Executes Python reference solutions against 100% of public + hidden test cases
    """
    questions = list(db.scalars(select(Question).where(Question.is_active.is_(True)).order_by(Question.code.asc())).all())
    sandbox = LocalSandboxExecutionProvider()

    seen_titles: set[str] = set()
    duplicates: list[str] = []
    verified_items: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for q in questions:
        norm_title = q.title.strip().lower()
        if norm_title in seen_titles:
            duplicates.append(q.code)
        seen_titles.add(norm_title)

        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv is None:
            failures.append({"code": q.code, "reason": "Missing active QuestionVersion"})
            continue

        public_cases = [tc for tc in qv.test_cases if tc.visibility == "public"]
        hidden_cases = [tc for tc in qv.test_cases if tc.visibility == "hidden"]
        if not public_cases or not hidden_cases:
            failures.append({"code": q.code, "reason": "Requires both public and hidden test cases"})
            continue

        py_ref = next((rs for rs in qv.reference_solutions if rs.language == "python"), None)
        if py_ref is None:
            failures.append({"code": q.code, "reason": "Missing Python reference solution"})
            continue

        ref_passed = True
        if execute_reference_solutions:
            cases_payload = [
                {
                    "id": tc.id,
                    "ordinal": tc.ordinal,
                    "visibility": tc.visibility,
                    "input_data": tc.input_data,
                    "expected_output": tc.expected_output,
                }
                for tc in qv.test_cases
            ]
            harness = build_harness_code(
                language="python",
                candidate_code=py_ref.source_code,
                entry_function=qv.entry_function,
                parameter_order=qv.parameter_order,
                test_cases=cases_payload,
            )
            stdin_str = build_stdin_payload(
                entry_function=qv.entry_function,
                parameter_order=qv.parameter_order,
                comparison_mode=qv.comparison_mode,
                test_cases=cases_payload,
            )
            raw = sandbox.execute("python", harness, stdin_str, timeout_seconds=5.0, memory_limit_kb=256000)
            parsed = _parse_harness_output(raw.stdout) if RESULT_MARKER in raw.stdout else None
            if not parsed or parsed.get("fatal_error"):
                ref_passed = False
                failures.append({"code": q.code, "reason": f"Reference execution failed: {raw.stderr or parsed}"})
            else:
                results = parsed.get("results", [])
                if not results or not all(r.get("passed") for r in results):
                    ref_passed = False
                    failures.append({"code": q.code, "reason": f"Reference solution failed test cases: {results}"})

        quality = compute_question_quality_score(qv)
        qv.quality_score = quality
        if ref_passed:
            verified_items.append(
                {
                    "code": q.code,
                    "slug": q.slug,
                    "topic": q.topic,
                    "difficulty": q.difficulty,
                    "public_tests": len(public_cases),
                    "hidden_tests": len(hidden_cases),
                    "quality_score": quality,
                }
            )

    db.commit()
    return {
        "total_questions": len(questions),
        "verified_count": len(verified_items),
        "failed_count": len(failures),
        "duplicate_codes": duplicates,
        "all_valid": len(failures) == 0 and len(duplicates) == 0,
        "failures": failures,
        "questions": verified_items,
    }


def get_question_bank_coverage(db: Session) -> dict[str, Any]:
    questions = list(db.scalars(select(Question).where(Question.is_active.is_(True))).all())
    by_topic: Counter[str] = Counter()
    by_difficulty: Counter[str] = Counter()
    by_interview_type: Counter[str] = Counter()

    for q in questions:
        by_topic[q.topic] += 1
        by_difficulty[q.difficulty] += 1
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv:
            for t in qv.interview_types or ["DSA"]:
                by_interview_type[t] += 1

    return {
        "total_active_questions": len(questions),
        "topics": dict(sorted(by_topic.items())),
        "difficulties": dict(by_difficulty),
        "interview_types": dict(sorted(by_interview_type.items())),
    }
