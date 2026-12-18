import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.questions.models import (
    Question,
    QuestionVersion,
    ReferenceSolution,
    TestCase,
)
from app.modules.questions.schemas import (
    PublicTestCaseResponse,
    QuestionDetailResponse,
    QuestionSummaryResponse,
)
from app.modules.questions.verifier import compute_question_quality_score


def validate_question_payload(raw: dict[str, Any]) -> None:
    required_keys = [
        "question_id",
        "slug",
        "title",
        "topic",
        "difficulty",
        "description_markdown",
        "constraints",
        "starter_code",
        "entry_function",
        "parameter_order",
        "test_cases",
        "reference_solutions",
        "evaluation_rubric",
    ]
    missing = [k for k in required_keys if not raw.get(k)]
    if missing:
        raise ValueError(f"Question payload missing required fields: {missing}")

    visibilities = {tc.get("visibility") for tc in raw["test_cases"]}
    if "public" not in visibilities or "hidden" not in visibilities:
        raise ValueError(
            f"Question {raw['question_id']} must include both public and hidden test cases."
        )


def upsert_question_from_dict(db: Session, raw: dict[str, Any]) -> Question:
    validate_question_payload(raw)
    code = str(raw["question_id"]).strip()
    version_str = str(raw.get("version", "1.0"))

    question = db.scalar(select(Question).where(Question.code == code))
    if question is None:
        question = Question(
            code=code,
            slug=raw["slug"],
            title=raw["title"],
            topic=raw["topic"],
            difficulty=raw["difficulty"],
            active_version=version_str,
            is_active=True,
            review_status="APPROVED",
        )
        db.add(question)
        db.flush()
    else:
        question.slug = raw["slug"]
        question.title = raw["title"]
        question.topic = raw["topic"]
        question.difficulty = raw["difficulty"]
        question.active_version = version_str

    qv = db.scalar(
        select(QuestionVersion).where(
            QuestionVersion.question_id == question.id,
            QuestionVersion.version == version_str,
        )
    )
    interview_types = raw.get("interview_types") or ["DSA"]
    attribution = str(raw.get("source_attribution", "MAITREYI Verified Problem Bank"))
    license_id = str(raw.get("license", "CC-BY-4.0"))

    if qv is None:
        qv = QuestionVersion(
            question_id=question.id,
            version=version_str,
            description_markdown=raw["description_markdown"],
            interview_types=interview_types,
            skills=raw.get("skills", []),
            supported_languages=raw.get("supported_languages", ["python"]),
            constraints=raw["constraints"],
            expected_complexity=raw.get("expected_complexity", {}),
            starter_code=raw["starter_code"],
            entry_function=raw["entry_function"],
            parameter_order=raw["parameter_order"],
            comparison_mode=raw.get("comparison_mode", "exact"),
            followup_probes=raw.get("followup_probes", []),
            evaluation_rubric=raw["evaluation_rubric"],
            source_attribution=attribution,
            license_spdx=license_id,
        )
        db.add(qv)
        db.flush()
    else:
        qv.description_markdown = raw["description_markdown"]
        qv.interview_types = interview_types
        qv.skills = raw.get("skills", [])
        qv.supported_languages = raw.get("supported_languages", ["python"])
        qv.constraints = raw["constraints"]
        qv.expected_complexity = raw.get("expected_complexity", {})
        qv.starter_code = raw["starter_code"]
        qv.entry_function = raw["entry_function"]
        qv.parameter_order = raw["parameter_order"]
        qv.comparison_mode = raw.get("comparison_mode", "exact")
        qv.followup_probes = raw.get("followup_probes", [])
        qv.evaluation_rubric = raw["evaluation_rubric"]
        qv.source_attribution = attribution
        qv.license_spdx = license_id
        db.query(TestCase).where(TestCase.question_version_id == qv.id).delete()
        db.query(ReferenceSolution).where(ReferenceSolution.question_version_id == qv.id).delete()

    for tc in raw["test_cases"]:
        db.add(
            TestCase(
                question_version_id=qv.id,
                ordinal=int(tc["ordinal"]),
                visibility=tc["visibility"],
                input_data=tc["input_data"],
                expected_output=tc["expected_output"],
                explanation=tc.get("explanation"),
                weight=int(tc.get("weight", 1)),
            )
        )

    for rs in raw["reference_solutions"]:
        db.add(
            ReferenceSolution(
                question_version_id=qv.id,
                language=rs["language"],
                source_code=rs["source_code"],
                time_complexity=rs.get("time_complexity", "O(n)"),
                space_complexity=rs.get("space_complexity", "O(n)"),
            )
        )

    db.flush()
    db.refresh(qv)
    qv.quality_score = compute_question_quality_score(qv)
    db.commit()
    db.refresh(question)
    return question


def seed_questions_from_directory(db: Session, questions_dir: Path) -> int:
    if not questions_dir.exists():
        return 0
    count = 0
    for file_path in sorted(questions_dir.glob("*.json")):
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        upsert_question_from_dict(db, raw)
        count += 1
    return count


def _get_active_version(db: Session, question: Question) -> QuestionVersion:
    qv = db.scalar(
        select(QuestionVersion).where(
            QuestionVersion.question_id == question.id,
            QuestionVersion.version == question.active_version,
        )
    )
    if qv is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Question {question.code} has no active version.",
        )
    return qv


def list_verified_questions(
    db: Session,
    difficulty: str | None = None,
    topic: str | None = None,
    interview_type: str | None = None,
) -> list[QuestionSummaryResponse]:
    stmt = select(Question).where(Question.is_active.is_(True)).order_by(Question.code.asc())
    if difficulty:
        stmt = stmt.where(Question.difficulty == difficulty)
    if topic:
        stmt = stmt.where(Question.topic == topic)

    questions = list(db.scalars(stmt).all())
    results: list[QuestionSummaryResponse] = []
    for q in questions:
        qv = _get_active_version(db, q)
        q_types = qv.interview_types or ["DSA"]
        if interview_type and interview_type not in q_types:
            continue
        results.append(
            QuestionSummaryResponse(
                id=q.id,
                code=q.code,
                slug=q.slug,
                title=q.title,
                topic=q.topic,
                difficulty=q.difficulty,
                interview_types=q_types,
                skills=qv.skills,
                supported_languages=qv.supported_languages,
                expected_complexity=qv.expected_complexity,
                quality_score=qv.quality_score,
            )
        )
    return results


def get_question_detail(db: Session, identifier: str) -> QuestionDetailResponse:
    question = db.scalar(
        select(Question).where(
            (Question.slug == identifier)
            | (Question.code == identifier)
            | (Question.id == identifier),
            Question.is_active.is_(True),
        )
    )
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question '{identifier}' not found.",
        )

    qv = _get_active_version(db, question)
    public_cases = [
        PublicTestCaseResponse(
            id=tc.id,
            ordinal=tc.ordinal,
            input_data=tc.input_data,
            expected_output=tc.expected_output,
            explanation=tc.explanation,
        )
        for tc in qv.test_cases
        if tc.visibility == "public"
    ]
    return QuestionDetailResponse(
        id=question.id,
        code=question.code,
        slug=question.slug,
        title=question.title,
        topic=question.topic,
        difficulty=question.difficulty,
        interview_types=qv.interview_types or ["DSA"],
        skills=qv.skills,
        supported_languages=qv.supported_languages,
        expected_complexity=qv.expected_complexity,
        quality_score=qv.quality_score,
        version=qv.version,
        description_markdown=qv.description_markdown,
        constraints=qv.constraints,
        starter_code=qv.starter_code,
        entry_function=qv.entry_function,
        parameter_order=qv.parameter_order,
        source_attribution=qv.source_attribution,
        license_spdx=qv.license_spdx,
        public_test_cases=public_cases,
    )
