from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.service import record_audit_log
from app.modules.candidates.service import get_candidate_profile
from app.modules.evaluation.models import Evaluation
from app.modules.interviews.models import Interview
from app.modules.questions.models import Question, QuestionVersion
from app.modules.submissions.models import Submission

SKILL_TAXONOMY: dict[str, str] = {
    "Arrays": "Data Structures",
    "Hash Maps": "Data Structures",
    "Stacks": "Data Structures",
    "Heaps": "Data Structures",
    "Linked Lists": "Data Structures",
    "Trees": "Data Structures",
    "Tries": "Data Structures",
    "Graphs": "Algorithms",
    "Advanced Graphs": "Algorithms",
    "Dynamic Programming": "Algorithms",
    "Binary Search": "Algorithms",
    "Sliding Window": "Algorithms",
    "Two Pointers": "Algorithms",
    "Greedy": "Algorithms",
    "Backtracking": "Algorithms",
    "Complexity Analysis": "Foundations",
    "Edge-Case Analysis": "Foundations",
    "System Design": "Systems & Architecture",
    "Database & SQL": "Systems & Architecture",
    "Operating Systems": "Systems & Architecture",
    "Networking": "Systems & Architecture",
    "AI/ML Engineering": "Specialized Engineering",
    "Cybersecurity": "Specialized Engineering",
}


def build_candidate_analytics_and_intelligence(db: Session, user: User) -> dict[str, Any]:
    """
    Phase 7.3 & Phase 8.2–8.3 Candidate Analytics, Skill Intelligence & Longitudinal Competency Profile.
    """
    interviews = list(
        db.scalars(
            select(Interview)
            .where(Interview.user_id == user.id)
            .order_by(Interview.created_at.asc())
        ).all()
    )
    interview_ids = [iv.id for iv in interviews]
    evals_by_iv: dict[str, Evaluation] = {}
    if interview_ids:
        for ev in db.scalars(
            select(Evaluation)
            .where(Evaluation.interview_id.in_(interview_ids))
            .order_by(Evaluation.created_at.asc())
        ).all():
            evals_by_iv[ev.interview_id] = ev

    submissions = list(
        db.scalars(
            select(Submission)
            .where(Submission.user_id == user.id)
            .order_by(Submission.created_at.asc())
        ).all()
    )

    # Historical score progression
    score_timeline: list[dict[str, Any]] = []
    dimension_history: dict[str, list[float]] = defaultdict(list)
    repeated_weaknesses: dict[str, int] = defaultdict(int)

    for iv in interviews:
        ev = evals_by_iv.get(iv.id)
        cfg = iv.config_snapshot or {}
        if ev is not None:
            score_timeline.append(
                {
                    "interview_id": iv.id,
                    "date": iv.created_at.isoformat(),
                    "interview_type": cfg.get("interview_type", "DSA"),
                    "difficulty": cfg.get("difficulty", "Easy"),
                    "overall_score": ev.overall_score,
                    "confidence": ev.confidence,
                }
            )
            for dim, val in (ev.dimension_scores or {}).items():
                dimension_history[dim].append(float(val))
                if float(val) < 60.0:
                    repeated_weaknesses[dim] += 1

    # Skill-to-evidence proficiency estimation
    skill_observations: dict[str, list[float]] = defaultdict(list)
    solved_question_ids: set[str] = set()

    for sub in submissions:
        if sub.execution_result is None:
            continue
        q = db.scalar(select(Question).where(Question.id == sub.question_id))
        qv = db.scalar(select(QuestionVersion).where(QuestionVersion.id == sub.question_version_id))
        if q is None or qv is None:
            continue
        er = sub.execution_result
        if sub.mode == "submit" and er.verdict == "ACCEPTED":
            solved_question_ids.add(q.id)
        ratio_score = round((er.passed_count / max(er.total_count, 1)) * 100.0, 1)
        for sk in (qv.skills or [q.topic]):
            skill_observations[sk].append(ratio_score)

    skill_proficiencies: list[dict[str, Any]] = []
    skill_gaps: list[str] = []
    for sk, vals in sorted(skill_observations.items()):
        prof = round(sum(vals) / len(vals), 1)
        conf = round(min(0.95, 0.35 + len(vals) * 0.15), 2)
        category = SKILL_TAXONOMY.get(sk, "General Engineering")
        skill_proficiencies.append(
            {
                "skill": sk,
                "category": category,
                "proficiency_score": prof,
                "confidence": conf,
                "evidence_count": len(vals),
            }
        )
        if prof < 65.0:
            skill_gaps.append(sk)

    # Personalized practice recommendations from unsolved verified questions targeting gaps
    all_questions = list(
        db.scalars(select(Question).where(Question.is_active.is_(True)).order_by(Question.code.asc())).all()
    )
    recommended_questions: list[dict[str, Any]] = []
    gap_set = set(skill_gaps)
    for q in all_questions:
        if q.id in solved_question_ids:
            continue
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv is None:
            continue
        overlap = gap_set.intersection(set(qv.skills or []))
        reason = (
            f"Targets identified skill gap in {', '.join(sorted(overlap))}"
            if overlap
            else f"Expands topic coverage in {q.topic} ({q.difficulty})"
        )
        recommended_questions.append(
            {
                "code": q.code,
                "slug": q.slug,
                "title": q.title,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "reason": reason,
                "priority": 1 if overlap else 2,
            }
        )
    recommended_questions.sort(key=lambda item: (item["priority"], item["code"]))

    avg_overall = (
        round(sum(x["overall_score"] for x in score_timeline) / len(score_timeline), 1)
        if score_timeline
        else 0.0
    )
    recent_delta = (
        round(score_timeline[-1]["overall_score"] - score_timeline[0]["overall_score"], 1)
        if len(score_timeline) >= 2
        else 0.0
    )

    return {
        "user_id": user.id,
        "average_overall_score": avg_overall,
        "longitudinal_improvement_delta": recent_delta,
        "evaluated_interviews_count": len(score_timeline),
        "total_submissions_count": len(submissions),
        "solved_questions_count": len(solved_question_ids),
        "score_timeline": score_timeline,
        "dimension_averages": {
            dim: round(sum(vals) / len(vals), 1) for dim, vals in dimension_history.items() if vals
        },
        "repeated_weaknesses": [
            {"dimension": dim, "occurrences": cnt}
            for dim, cnt in sorted(repeated_weaknesses.items(), key=lambda x: -x[1])
        ],
        "skill_proficiencies": skill_proficiencies,
        "skill_gaps": skill_gaps,
        "recommended_practice": recommended_questions[:6],
    }


def export_candidate_data_bundle(db: Session, user: User) -> dict[str, Any]:
    """Candidate-controlled full portable JSON export (Phase 8.3 & Phase 13 Privacy)."""
    profile = get_candidate_profile(db, user)
    intelligence = build_candidate_analytics_and_intelligence(db, user)
    submissions = list(
        db.scalars(select(Submission).where(Submission.user_id == user.id).order_by(Submission.created_at.asc())).all()
    )
    record_audit_log(
        db,
        action="candidate.data_exported",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
    )
    db.commit()
    return {
        "profile": profile.model_dump(mode="json"),
        "competency_intelligence": intelligence,
        "submissions_count": len(submissions),
        "submissions": [
            {
                "id": s.id,
                "question_id": s.question_id,
                "language": s.language,
                "mode": s.mode,
                "status": s.status,
                "created_at": s.created_at.isoformat(),
                "code_sha256": s.code_sha256,
            }
            for s in submissions
        ],
    }


def delete_candidate_account(db: Session, user: User) -> None:
    from app.modules.auth.dependencies import assert_not_demo_sandbox

    assert_not_demo_sandbox(user, "delete the shared demo sandbox account")
    record_audit_log(
        db,
        action="candidate.account_deleted",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
    )
    db.delete(user)
    db.commit()
