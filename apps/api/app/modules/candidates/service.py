from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.candidates.models import (
    CandidatePreference,
    CandidateProfile,
    CandidateSkill,
)
from app.modules.candidates.schemas import (
    CandidateDashboardStats,
    CandidatePreferencePayload,
    CandidateProfileResponse,
    CandidateProfileUpdateRequest,
    SkillItem,
)
from app.modules.execution.models import ExecutionResult
from app.modules.interviews.models import Interview
from app.modules.submissions.models import Submission


def _compute_candidate_stats(db: Session, user_id: str) -> CandidateDashboardStats:
    total_interviews = (
        db.scalar(select(func.count()).select_from(Interview).where(Interview.user_id == user_id))
        or 0
    )
    completed_interviews = (
        db.scalar(
            select(func.count())
            .select_from(Interview)
            .where(Interview.user_id == user_id, Interview.status == "COMPLETED")
        )
        or 0
    )
    total_submissions = (
        db.scalar(
            select(func.count())
            .select_from(Submission)
            .where(Submission.user_id == user_id, Submission.mode == "submit")
        )
        or 0
    )
    accepted_submissions = (
        db.scalar(
            select(func.count())
            .select_from(Submission)
            .join(ExecutionResult, ExecutionResult.submission_id == Submission.id)
            .where(
                Submission.user_id == user_id,
                Submission.mode == "submit",
                ExecutionResult.verdict == "ACCEPTED",
            )
        )
        or 0
    )
    solved_questions_count = (
        db.scalar(
            select(func.count(func.distinct(Submission.question_id)))
            .select_from(Submission)
            .join(ExecutionResult, ExecutionResult.submission_id == Submission.id)
            .where(
                Submission.user_id == user_id,
                Submission.mode == "submit",
                ExecutionResult.verdict == "ACCEPTED",
            )
        )
        or 0
    )
    acceptance_rate = (
        round((accepted_submissions / total_submissions) * 100.0, 1)
        if total_submissions > 0
        else 0.0
    )
    return CandidateDashboardStats(
        total_interviews=int(total_interviews),
        completed_interviews=int(completed_interviews),
        total_submissions=int(total_submissions),
        accepted_submissions=int(accepted_submissions),
        acceptance_rate=acceptance_rate,
        solved_questions_count=int(solved_questions_count),
    )


def get_candidate_profile(db: Session, user: User) -> CandidateProfileResponse:
    profile = user.profile
    if profile is None:
        profile = CandidateProfile(
            user_id=user.id,
            full_name=user.email.split("@")[0],
        )
        db.add(profile)
        db.commit()
        db.refresh(user)

    prefs = user.preferences
    if prefs is None:
        prefs = CandidatePreference(user_id=user.id)
        db.add(prefs)
        db.commit()
        db.refresh(user)

    return CandidateProfileResponse(
        user_id=user.id,
        email=user.email,
        full_name=profile.full_name,
        target_role=profile.target_role,
        experience_level=profile.experience_level,
        primary_language=profile.primary_language,
        bio=profile.bio,
        skills=[
            SkillItem(skill=s.skill, proficiency=s.proficiency)
            for s in sorted(user.skills, key=lambda item: item.skill.lower())
        ],
        preferences=CandidatePreferencePayload(
            preferred_difficulty=prefs.preferred_difficulty,  # type: ignore[arg-type]
            preferred_duration_minutes=prefs.preferred_duration_minutes,  # type: ignore[arg-type]
            preferred_languages=prefs.preferred_languages or ["python"],  # type: ignore[arg-type]
        ),
        stats=_compute_candidate_stats(db, user.id),
    )


def update_candidate_profile(
    db: Session,
    user: User,
    payload: CandidateProfileUpdateRequest,
) -> CandidateProfileResponse:
    profile = user.profile or CandidateProfile(user_id=user.id, full_name=user.email.split("@")[0])
    if user.profile is None:
        db.add(profile)

    if payload.full_name is not None:
        profile.full_name = payload.full_name.strip()
    if payload.target_role is not None:
        profile.target_role = payload.target_role
    if payload.experience_level is not None:
        profile.experience_level = payload.experience_level
    if payload.primary_language is not None:
        profile.primary_language = payload.primary_language
    if payload.bio is not None:
        profile.bio = payload.bio

    if payload.skills is not None:
        db.query(CandidateSkill).where(CandidateSkill.user_id == user.id).delete()
        seen: set[str] = set()
        for item in payload.skills:
            norm = item.skill.strip()
            if norm and norm.lower() not in seen:
                seen.add(norm.lower())
                db.add(
                    CandidateSkill(
                        user_id=user.id,
                        skill=norm,
                        proficiency=item.proficiency,
                    )
                )

    if payload.preferences is not None:
        prefs = user.preferences or CandidatePreference(user_id=user.id)
        if user.preferences is None:
            db.add(prefs)
        prefs.preferred_difficulty = payload.preferences.preferred_difficulty
        prefs.preferred_duration_minutes = payload.preferences.preferred_duration_minutes
        prefs.preferred_languages = list(payload.preferences.preferred_languages)

    db.commit()
    db.refresh(user)
    return get_candidate_profile(db, user)
