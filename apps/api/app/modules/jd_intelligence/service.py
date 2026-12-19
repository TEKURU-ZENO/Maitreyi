from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.llm.client import call_structured_llm
from app.modules.auth.models import User
from app.modules.evaluation.rubrics import resolve_rubric_weights
from app.modules.interviews.schemas import InterviewConfigurationRequest
from app.modules.interviews.service import create_interview
from app.modules.jd_intelligence.models import JobDescriptionPlan
from app.modules.questions.models import Question, QuestionVersion
from app.modules.recruiters.models import RecruiterAssessment

COMPETENCY_KEYWORDS: dict[str, tuple[list[str], str]] = {
    "Transformers & Attention": (["transformer", "attention", "llm", "gpt", "autoregressive", "flashattention"], "AI/ML"),
    "LoRA & Fine-Tuning": (["lora", "peft", "fine-tun", "sft", "rlhf", "dpo", "adapter"], "AI/ML"),
    "RAG & Vector Search": (["rag", "retrieval", "embedding", "vector", "bm25", "rerank", "search"], "AI/ML"),
    "LLM Inference & KV-Cache": (["vllm", "kv-cache", "inference", "serving", "throughput", "latency", "quantization"], "AI/ML"),
    "Model Evaluation & Calibration": (["calibration", "ece", "benchmark", "eval", "auc", "precision", "drift"], "AI/ML"),
    "Distributed Systems": (["distributed", "consistent hash", "shard", "replication", "consensus", "microservice", "kafka"], "System Design"),
    "Rate Limiting & API Resilience": (["rate limit", "token bucket", "api", "fastapi", "rest", "grpc", "backpressure"], "Backend"),
    "Database & SQL Analytics": (["sql", "postgres", "window function", "query", "index", "olap", "etl"], "Database"),
    "Stream Processing": (["flink", "spark", "streaming", "watermark", "event-time", "pipeline"], "Data Engineering"),
    "Frontend & Virtual DOM": (["react", "next.js", "typescript", "dom", "frontend", "ui", "reconcil"], "Frontend"),
    "Network & Security": (["cidr", "routing", "security", "replay", "tls", "hmac", "auth", "owasp"], "Cybersecurity"),
    "Core Algorithms & Data Structures": (["algorithm", "data structure", "complexity", "graph", "dynamic programming", "python"], "DSA"),
}


class JDAnalyzeRequest(BaseModel):
    title: str = Field(default="Extracted Technical Interview Plan", min_length=2, max_length=200)
    raw_jd_text: str = Field(..., min_length=20, max_length=30_000)
    organization_id: str | None = None


class JDPlanUpdateRequest(BaseModel):
    title: str | None = None
    seniority_level: Literal["Fresher", "Junior", "Intermediate", "Senior"] | None = None
    recommended_difficulty: Literal["Easy", "Medium", "Hard"] | None = None
    recommended_duration_minutes: Literal[15, 30, 45, 60] | None = None
    mandatory_skills: list[str] | None = None
    optional_skills: list[str] | None = None
    selected_question_slugs: list[str] | None = None
    rubric_weights: dict[str, float] | None = None


def _serialize_plan(plan: JobDescriptionPlan) -> dict[str, Any]:
    return {
        "id": plan.id,
        "title": plan.title,
        "detected_role": plan.detected_role,
        "interview_type": plan.interview_type,
        "seniority_level": plan.seniority_level,
        "recommended_difficulty": plan.recommended_difficulty,
        "recommended_duration_minutes": plan.recommended_duration_minutes,
        "mandatory_skills": plan.mandatory_skills,
        "optional_skills": plan.optional_skills,
        "interview_sections": plan.interview_sections,
        "selected_question_slugs": plan.selected_question_slugs,
        "rubric_weights": plan.rubric_weights,
        "intelligence_focus": plan.intelligence_focus,
        "status": plan.status,
        "published_assessment_id": plan.published_assessment_id,
        "created_at": plan.created_at.isoformat(),
    }


def analyze_job_description(
    db: Session,
    user: User,
    payload: JDAnalyzeRequest,
) -> dict[str, Any]:
    """
    Phase B Job-Description-to-Interview Creation Engine:
    - Extracts seniority, role, mandatory vs optional competencies
    - Maps verified questions from the 30-problem library to extracted skills
    - Generates editable interview sections + 6-Intelligence rubric weights
    """
    text_lower = payload.raw_jd_text.lower()
    preferred_section = text_lower.split("nice to have")[0] if "nice to have" in text_lower else text_lower
    optional_section = text_lower.split("nice to have")[1] if "nice to have" in text_lower else ""
    if "preferred" in preferred_section and not optional_section:
        parts = preferred_section.split("preferred", 1)
        preferred_section, optional_section = parts[0], parts[1]

    mandatory: list[str] = []
    optional: list[str] = []
    track_votes: dict[str, int] = {}

    for comp_name, (keywords, track) in COMPETENCY_KEYWORDS.items():
        if any(kw in preferred_section for kw in keywords):
            mandatory.append(comp_name)
            track_votes[track] = track_votes.get(track, 0) + 2
        elif optional_section and any(kw in optional_section for kw in keywords):
            optional.append(comp_name)
            track_votes[track] = track_votes.get(track, 0) + 1

    if not mandatory:
        mandatory = ["Core Algorithms & Data Structures", "Rate Limiting & API Resilience"]
        track_votes["DSA"] = 2

    primary_track = max(track_votes.items(), key=lambda item: item[1])[0]
    role_map = {
        "AI/ML": "AI/ML",
        "System Design": "Backend",
        "Backend": "Backend",
        "Database": "Data Engineering",
        "Data Engineering": "Data Engineering",
        "Frontend": "Frontend",
        "Cybersecurity": "Cybersecurity",
        "DSA": "SDE",
    }
    detected_role = role_map.get(primary_track, "SDE")

    if any(tok in text_lower for tok in ("staff", "principal", "lead", "senior", "5+ years", "4+ years")):
        seniority = "Senior"
        difficulty = "Hard"
        duration = 60
    elif any(tok in text_lower for tok in ("intern", "new grad", "fresher", "0-1 year", "entry")):
        seniority = "Fresher"
        difficulty = "Easy"
        duration = 30
    elif any(tok in text_lower for tok in ("junior", "1+ year", "1-2 years")):
        seniority = "Junior"
        difficulty = "Medium"
        duration = 30
    else:
        seniority = "Intermediate"
        difficulty = "Medium"
        duration = 45

    # Score all 30 verified questions against extracted competencies
    all_questions = list(db.scalars(select(Question).where(Question.is_active.is_(True))).all())
    ranked_questions: list[tuple[float, Question, QuestionVersion]] = []
    mandatory_words = set(" ".join(mandatory).lower().replace("&", " ").split())

    for q in all_questions:
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv is None:
            continue
        score = 0.0
        if primary_track in (qv.interview_types or []):
            score += 35.0
        if q.difficulty == difficulty:
            score += 20.0
        q_words = set(" ".join([q.title, q.topic, *(qv.skills or [])]).lower().split())
        score += len(mandatory_words.intersection(q_words)) * 12.0
        ranked_questions.append((score, q, qv))

    ranked_questions.sort(key=lambda x: (-x[0], x[1].code))
    target_q_count = 3 if duration >= 45 else 2
    picked = ranked_questions[:target_q_count]
    selected_slugs = [q.slug for _, q, _ in picked]

    rubric = resolve_rubric_weights(detected_role, primary_track)

    def _fallback_plan() -> dict[str, Any]:
        sections = [
            {
                "section_order": 1,
                "title": f"Hands-On {primary_track} Implementation & Verification",
                "duration_minutes": int(duration * 0.55),
                "competencies_tested": mandatory[:3],
                "mapped_questions": [
                    {"code": q.code, "slug": q.slug, "title": q.title, "difficulty": q.difficulty}
                    for _, q, _ in picked
                ],
            },
            {
                "section_order": 2,
                "title": "Adaptive Complexity, Edge-Case & Trade-Off Defense",
                "duration_minutes": int(duration * 0.25),
                "competencies_tested": ["Reasoning Intelligence", "Adaptation Intelligence"],
                "mapped_questions": [],
            },
            {
                "section_order": 3,
                "title": "AI Fluency & Production Engineering Judgment",
                "duration_minutes": duration - int(duration * 0.55) - int(duration * 0.25),
                "competencies_tested": optional[:2] or ["AI Fluency", "Engineering Intelligence"],
                "mapped_questions": [],
            },
        ]
        return {
            "mandatory_skills": mandatory,
            "optional_skills": optional,
            "sections": sections,
        }

    llm_out = call_structured_llm(
        db=db,
        task_type="jd_competency_extraction",
        system_prompt=(
            "You are MAITREYI's Job Description Intelligence Engine. Extract mandatory_skills (list of strings) "
            "and optional_skills (list of strings) from the JD. Return strict JSON with keys: "
            "mandatory_skills, optional_skills."
        ),
        user_prompt=f"Title: {payload.title}\nJD:\n{payload.raw_jd_text[:5000]}",
        fallback_builder=_fallback_plan,
        user_id=user.id,
    )
    fb = _fallback_plan()
    final_mandatory = [str(s) for s in (llm_out.get("mandatory_skills") or fb["mandatory_skills"])][:8] or mandatory
    final_optional = [str(s) for s in (llm_out.get("optional_skills") or fb["optional_skills"])][:6]

    intelligence_focus = {
        "execution_intelligence": 0.25,
        "reasoning_intelligence": 0.22,
        "adaptation_intelligence": 0.16,
        "ai_fluency": 0.14 if "ai" in text_lower or "llm" in text_lower or "agent" in text_lower else 0.10,
        "engineering_intelligence": 0.13 if "ai" in text_lower else 0.17,
        "communication_intelligence": 0.10,
    }

    plan = JobDescriptionPlan(
        user_id=user.id,
        organization_id=payload.organization_id,
        title=payload.title.strip(),
        raw_jd_text=payload.raw_jd_text,
        detected_role=detected_role,
        interview_type=primary_track,
        seniority_level=seniority,
        recommended_difficulty=difficulty,
        recommended_duration_minutes=duration,
        mandatory_skills=final_mandatory,
        optional_skills=final_optional,
        interview_sections=fb["sections"],
        selected_question_slugs=selected_slugs,
        rubric_weights=rubric,
        intelligence_focus=intelligence_focus,
        status="DRAFT",
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


def update_jd_plan(
    db: Session,
    user: User,
    plan_id: str,
    payload: JDPlanUpdateRequest,
) -> dict[str, Any]:
    plan = db.scalar(select(JobDescriptionPlan).where(JobDescriptionPlan.id == plan_id))
    if plan is None or plan.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="JD plan not found.")

    if payload.title is not None:
        plan.title = payload.title.strip()
    if payload.seniority_level is not None:
        plan.seniority_level = payload.seniority_level
    if payload.recommended_difficulty is not None:
        plan.recommended_difficulty = payload.recommended_difficulty
    if payload.recommended_duration_minutes is not None:
        plan.recommended_duration_minutes = payload.recommended_duration_minutes
    if payload.mandatory_skills is not None:
        plan.mandatory_skills = payload.mandatory_skills
    if payload.optional_skills is not None:
        plan.optional_skills = payload.optional_skills
    if payload.selected_question_slugs is not None:
        plan.selected_question_slugs = payload.selected_question_slugs
    if payload.rubric_weights is not None:
        plan.rubric_weights = payload.rubric_weights

    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


def launch_or_publish_jd_plan(
    db: Session,
    user: User,
    plan_id: str,
    publish_to_org_id: str | None = None,
) -> dict[str, Any]:
    plan = db.scalar(select(JobDescriptionPlan).where(JobDescriptionPlan.id == plan_id))
    if plan is None or plan.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="JD plan not found.")

    if publish_to_org_id:
        assessment = RecruiterAssessment(
            organization_id=publish_to_org_id,
            created_by_user_id=user.id,
            title=plan.title,
            job_role=plan.detected_role,
            interview_type=plan.interview_type,
            difficulty=plan.recommended_difficulty,
            duration_minutes=plan.recommended_duration_minutes,
            custom_rubric=plan.rubric_weights,
            question_slugs=plan.selected_question_slugs,
        )
        db.add(assessment)
        db.flush()
        plan.status = "PUBLISHED"
        plan.organization_id = publish_to_org_id
        plan.published_assessment_id = assessment.id
        db.commit()
        return {"plan": _serialize_plan(plan), "published_assessment_id": assessment.id}

    # Candidate / Founder immediate launch from JD plan!
    iv = create_interview(
        db=db,
        user=user,
        payload=InterviewConfigurationRequest(
            job_role=plan.detected_role,  # type: ignore[arg-type]
            experience_level=plan.seniority_level,  # type: ignore[arg-type]
            interview_type=plan.interview_type,  # type: ignore[arg-type]
            difficulty=plan.recommended_difficulty,  # type: ignore[arg-type]
            programming_language="python",
            duration_minutes=plan.recommended_duration_minutes,  # type: ignore[arg-type]
            allow_ai_assistant=True,
            question_slug=plan.selected_question_slugs[0] if len(plan.selected_question_slugs) == 1 else None,
        ),
    )
    plan.status = "PUBLISHED"
    db.commit()
    return {"plan": _serialize_plan(plan), "launched_interview_id": iv.id}


def list_jd_plans(db: Session, user: User) -> list[dict[str, Any]]:
    rows = list(
        db.scalars(
            select(JobDescriptionPlan)
            .where(JobDescriptionPlan.user_id == user.id)
            .order_by(JobDescriptionPlan.created_at.desc())
        ).all()
    )
    return [_serialize_plan(r) for r in rows]
