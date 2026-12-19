from collections import Counter
import json
from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.llm.client import call_structured_llm_with_meta
from app.modules.auth.dependencies import assert_not_demo_sandbox
from app.modules.auth.models import User
from app.modules.auth.service import record_audit_log
from app.modules.evaluation.rubrics import DIMENSIONS, resolve_rubric_weights
from app.modules.interviews.schemas import InterviewConfigurationRequest
from app.modules.interviews.service import create_interview
from app.modules.jd_intelligence.models import JobDescriptionPlan
from app.modules.jd_intelligence.ontology import (
    COMPETENCY_ONTOLOGY,
    extract_structured_jd_signals,
    normalize_skill_to_ontology,
    semantic_question_match_score,
)
from app.modules.questions.models import Question, QuestionVersion
from app.modules.recruiters.models import Organization, OrganizationMember, RecruiterAssessment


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


class JDCompetencyItemSchema(BaseModel):
    skill: str
    evidence_quote: str = ""


class JDExtractionLLMOutput(BaseModel):
    seniority_level: Literal["Fresher", "Junior", "Intermediate", "Senior"] = "Intermediate"
    mandatory_skills: list[str] = Field(default_factory=list)
    optional_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)


def _normalize_and_validate_rubric(weights: dict[str, float]) -> dict[str, float]:
    filtered = {dim: max(0.0, float(weights.get(dim, 0.0))) for dim in DIMENSIONS}
    total = sum(filtered.values())
    if total <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rubric weights must contain positive values across valid dimensions.",
        )
    normalized = {dim: round(val / total, 3) for dim, val in filtered.items()}
    drift = round(1.0 - sum(normalized.values()), 3)
    normalized["functional_correctness"] = round(normalized["functional_correctness"] + drift, 3)
    return normalized


def _infer_seniority_baseline(text_lower: str) -> Literal["Fresher", "Junior", "Intermediate", "Senior"]:
    if any(tok in text_lower for tok in ("staff", "principal", "lead", "senior", "6+ years", "5+ years", "4+ years")):
        return "Senior"
    if any(tok in text_lower for tok in ("intern", "new grad", "fresher", "0-1 year", "entry")):
        return "Fresher"
    if any(tok in text_lower for tok in ("junior", "1+ year", "1-2 years")):
        return "Junior"
    return "Intermediate"


def _serialize_plan(plan: JobDescriptionPlan) -> dict[str, Any]:
    return {
        "id": plan.id,
        "title": plan.title,
        "organization_id": plan.organization_id,
        "detected_role": plan.detected_role,
        "interview_type": plan.interview_type,
        "seniority_level": plan.seniority_level,
        "recommended_difficulty": plan.recommended_difficulty,
        "recommended_duration_minutes": plan.recommended_duration_minutes,
        "mandatory_skills": plan.mandatory_skills,
        "optional_skills": plan.optional_skills,
        "responsibilities": plan.responsibilities or [],
        "competency_evidence": plan.competency_evidence or [],
        "competency_coverage": plan.competency_coverage or {},
        "interview_sections": plan.interview_sections,
        "selected_question_slugs": plan.selected_question_slugs,
        "rubric_weights": plan.rubric_weights,
        "intelligence_focus": plan.intelligence_focus,
        "status": plan.status,
        "approved_by_user_id": plan.approved_by_user_id,
        "published_assessment_id": plan.published_assessment_id,
        "ai_attribution": plan.ai_attribution or {},
        "created_at": plan.created_at.isoformat(),
    }


def analyze_job_description(
    db: Session,
    user: User,
    payload: JDAnalyzeRequest,
) -> dict[str, Any]:
    """
    Phase 2 Ontology-Driven JD-to-Interview Engine:
    1. Extracts structured JD evidence quotes & responsibilities + runs LLM extraction with Pydantic validation
    2. Normalizes all extracted skills onto `COMPETENCY_ONTOLOGY`
    3. Drives role, track, difficulty, duration, semantic question selection, competency-tailored rubric weights,
       and interview sections directly from the normalized extracted competencies.
    """
    if payload.organization_id:
        assert_not_demo_sandbox(user, "create organization-scoped JD plans")
        _assert_recruiter_org_publisher(db, user, payload.organization_id)

    text_lower = payload.raw_jd_text.lower()
    baseline_seniority = _infer_seniority_baseline(text_lower)
    jd_signals = extract_structured_jd_signals(payload.raw_jd_text)
    signal_evidence: list[dict[str, Any]] = jd_signals["competency_evidence"]

    def _fallback_extraction() -> dict[str, Any]:
        mand = [e["competency_label"] for e in signal_evidence if e["priority"] == "mandatory"]
        opt = [e["competency_label"] for e in signal_evidence if e["priority"] == "optional"]
        if not mand:
            mand = ["Core Algorithms, Graphs & Dynamic Programming", "API Resilience, Rate Limiting & Backpressure"]
        return {
            "seniority_level": baseline_seniority,
            "mandatory_skills": mand,
            "optional_skills": opt,
            "responsibilities": jd_signals["responsibilities"],
        }

    llm_out, llm_meta = call_structured_llm_with_meta(
        db=db,
        task_type="jd_competency_extraction",
        system_prompt=(
            "You are MAITREYI's Job Description Intelligence Engine. Extract seniority_level "
            "(Fresher|Junior|Intermediate|Senior), mandatory_skills (list of strings), optional_skills "
            "(list of strings), and responsibilities (list of strings) strictly grounded in the JD text. "
            "Return strict JSON with keys: seniority_level, mandatory_skills, optional_skills, responsibilities."
        ),
        user_prompt=f"Title: {payload.title}\nJD:\n{payload.raw_jd_text[:6000]}",
        fallback_builder=_fallback_extraction,
        response_schema=JDExtractionLLMOutput,
        user_id=user.id,
    )
    fb = _fallback_extraction()

    # Merge & normalize LLM-extracted skills + verbatim JD evidence quotes onto the canonical ontology
    evidence_by_id = {e["competency_id"]: dict(e) for e in signal_evidence}
    normalized_comps: dict[str, dict[str, Any]] = {}

    for e in signal_evidence:
        cid = e["competency_id"]
        node = COMPETENCY_ONTOLOGY[cid]
        normalized_comps[cid] = {
            "competency_id": cid,
            "canonical_label": node["label"],
            "raw_skill": node["label"],
            "track": node["track"],
            "role": node["role"],
            "rubric_boost": node["rubric_boost"],
            "priority": e["priority"],
            "evidence_quote": e["evidence_quote"],
            "confidence": e["confidence"],
        }

    for raw_s in (llm_out.get("mandatory_skills") or fb["mandatory_skills"])[:8]:
        mapped = normalize_skill_to_ontology(str(raw_s))
        cid = mapped["competency_id"]
        if cid not in normalized_comps:
            ev_q = evidence_by_id.get(cid, {}).get("evidence_quote") or f"Inferred from requirement: '{raw_s}'"
            normalized_comps[cid] = {
                **mapped,
                "priority": "mandatory",
                "evidence_quote": ev_q,
                "confidence": mapped["match_confidence"],
            }

    for raw_opt in (llm_out.get("optional_skills") or fb["optional_skills"])[:6]:
        mapped = normalize_skill_to_ontology(str(raw_opt))
        cid = mapped["competency_id"]
        if cid not in normalized_comps:
            ev_q = evidence_by_id.get(cid, {}).get("evidence_quote") or f"Inferred from optional skill: '{raw_opt}'"
            normalized_comps[cid] = {
                **mapped,
                "priority": "optional",
                "evidence_quote": ev_q,
                "confidence": mapped["match_confidence"],
            }

    if not normalized_comps:
        default_node = COMPETENCY_ONTOLOGY["comp_core_dsa"]
        normalized_comps[default_node["id"]] = {
            "competency_id": default_node["id"],
            "canonical_label": default_node["label"],
            "raw_skill": default_node["label"],
            "track": default_node["track"],
            "role": default_node["role"],
            "rubric_boost": default_node["rubric_boost"],
            "priority": "mandatory",
            "evidence_quote": payload.raw_jd_text[:180],
            "confidence": 0.60,
        }

    comp_list = list(normalized_comps.values())
    mandatory_comps = [c for c in comp_list if c["priority"] == "mandatory"] or comp_list[:1]
    optional_comps = [c for c in comp_list if c["priority"] == "optional"]

    # Derive primary role & track directly from weighted extracted competencies!
    track_weights: Counter[str] = Counter()
    role_weights: Counter[str] = Counter()
    for c in comp_list:
        w = (2.5 if c["priority"] == "mandatory" else 1.0) * float(c.get("confidence", 0.7))
        track_weights[c["track"]] += w  # type: ignore[assignment]
        role_weights[c["role"]] += w  # type: ignore[assignment]

    primary_track = track_weights.most_common(1)[0][0]
    detected_role = role_weights.most_common(1)[0][0]

    # Calibrate seniority (explicit numeric/title evidence overrides ambiguous LLM guesses)
    seniority = baseline_seniority
    difficulty_map: dict[str, Literal["Easy", "Medium", "Hard"]] = {
        "Fresher": "Easy",
        "Junior": "Medium",
        "Intermediate": "Medium",
        "Senior": "Hard",
    }
    duration_map: dict[str, int] = {
        "Fresher": 30,
        "Junior": 30,
        "Intermediate": 45,
        "Senior": 60,
    }
    difficulty = difficulty_map[seniority]
    duration = duration_map[seniority]

    # Semantic question-to-competency matching across all verified questions
    all_questions = list(db.scalars(select(Question).where(Question.is_active.is_(True))).all())
    scored_questions: list[tuple[float, Question, QuestionVersion, list[str]]] = []
    for q in all_questions:
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv is None:
            continue
        q_score, covered_labels = semantic_question_match_score(
            question_title=q.title,
            question_topic=q.topic,
            question_difficulty=q.difficulty,
            question_description=qv.description_markdown,
            question_skills=list(qv.skills or []),
            question_tracks=list(qv.interview_types or []),
            normalized_competencies=comp_list,
            target_difficulty=difficulty,
        )
        scored_questions.append((q_score, q, qv, covered_labels))

    scored_questions.sort(key=lambda item: (-item[0], item[1].code))
    target_q_count = 3 if duration >= 45 else 2

    # Greedy coverage-maximizing question selection (avoids picking 3 redundant questions on the same single sub-skill)
    picked: list[tuple[float, Question, QuestionVersion, list[str]]] = []
    covered_set: set[str] = set()
    remaining = list(scored_questions)
    while len(picked) < target_q_count and remaining:
        best_idx = 0
        best_marginal = -1.0
        for idx, (base_s, _q, _qv, cov_labels) in enumerate(remaining):
            new_cov = len(set(cov_labels) - covered_set)
            marginal = base_s + new_cov * 22.0
            if marginal > best_marginal:
                best_marginal = marginal
                best_idx = idx
        chosen = remaining.pop(best_idx)
        picked.append(chosen)
        covered_set.update(chosen[3])

    selected_slugs = [q.slug for _, q, _, _ in picked]
    mandatory_labels = [c["canonical_label"] for c in mandatory_comps]
    optional_labels = [c["canonical_label"] for c in optional_comps]
    uncovered_mandatory = [lbl for lbl in mandatory_labels if lbl not in covered_set]
    coverage_ratio = round(
        (len(mandatory_labels) - len(uncovered_mandatory)) / max(len(mandatory_labels), 1),
        3,
    )

    competency_coverage = {
        "mandatory_count": len(mandatory_labels),
        "covered_mandatory": [lbl for lbl in mandatory_labels if lbl in covered_set],
        "uncovered_mandatory_for_oral_probing": uncovered_mandatory,
        "coverage_ratio": coverage_ratio,
        "question_competency_map": [
            {
                "question_code": q.code,
                "question_slug": q.slug,
                "question_title": q.title,
                "difficulty": q.difficulty,
                "semantic_relevance_score": sc,
                "covered_competencies": cov,
            }
            for sc, q, _, cov in picked
        ],
    }

    # Synthesize competency-specific evaluation rubric weights (boosting dimensions emphasized by extracted skills!)
    base_rubric = dict(resolve_rubric_weights(detected_role, primary_track))
    for c in mandatory_comps:
        boost_dim = c["rubric_boost"]
        base_rubric[boost_dim] = base_rubric.get(boost_dim, 0.15) + 0.03
    rubric = _normalize_and_validate_rubric(base_rubric)

    # Generate role & competency-driven interview sections with per-question time allocation
    coding_minutes = int(duration * 0.58)
    per_q_min = max(10, coding_minutes // max(len(picked), 1))
    discussion_minutes = int(duration * 0.24)
    judgment_minutes = max(5, duration - coding_minutes - discussion_minutes)

    sections = [
        {
            "section_order": 1,
            "title": f"Hands-On {detected_role} ({primary_track}) Implementation & Verification",
            "duration_minutes": coding_minutes,
            "competencies_tested": mandatory_labels[:4],
            "mapped_questions": [
                {
                    "code": q.code,
                    "slug": q.slug,
                    "title": q.title,
                    "difficulty": q.difficulty,
                    "allocated_minutes": per_q_min,
                    "semantic_score": sc,
                    "covered_competencies": cov,
                }
                for sc, q, _, cov in picked
            ],
        },
        {
            "section_order": 2,
            "title": "Adaptive Invariant, Complexity & Uncovered-Competency Probing",
            "duration_minutes": discussion_minutes,
            "competencies_tested": uncovered_mandatory or ["Reasoning Intelligence", "Adaptation Intelligence"],
            "mapped_questions": [],
        },
        {
            "section_order": 3,
            "title": "AI Fluency, Production Trade-Offs & System Ownership",
            "duration_minutes": judgment_minutes,
            "competencies_tested": optional_labels[:3] or ["AI Fluency", "Engineering Intelligence"],
            "mapped_questions": [],
        },
    ]

    responsibilities = [str(r) for r in (llm_out.get("responsibilities") or jd_signals["responsibilities"])][:6]
    competency_evidence = [
        {
            "competency_id": c["competency_id"],
            "competency_label": c["canonical_label"],
            "priority": c["priority"],
            "track": c["track"],
            "evidence_quote": c["evidence_quote"],
            "confidence": c["confidence"],
        }
        for c in comp_list
    ]

    intelligence_focus = {
        "execution_intelligence": 0.25,
        "reasoning_intelligence": 0.23,
        "adaptation_intelligence": 0.16,
        "ai_fluency": 0.14 if detected_role == "AI/ML" or "agent" in text_lower else 0.10,
        "engineering_intelligence": 0.12 if detected_role == "AI/ML" else 0.16,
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
        mandatory_skills=mandatory_labels,
        optional_skills=optional_labels,
        responsibilities=responsibilities,
        competency_evidence=competency_evidence,
        competency_coverage=competency_coverage,
        interview_sections=sections,
        selected_question_slugs=selected_slugs,
        rubric_weights=rubric,
        intelligence_focus=intelligence_focus,
        ai_attribution=llm_meta.to_dict(),
        status="DRAFT",
    )
    db.add(plan)
    record_audit_log(
        db,
        action="jd_plan.created",
        resource_type="jd_interview_plan",
        actor_user_id=user.id,
        organization_id=payload.organization_id,
        metadata={"detected_role": detected_role, "coverage_ratio": coverage_ratio},
    )
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


def _assert_recruiter_org_publisher(db: Session, user: User, org_id: str) -> Organization:
    assert_not_demo_sandbox(user, "publish assessments to an organization")
    org = db.scalar(select(Organization).where(Organization.id == org_id))
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if user.role == "admin":
        return org
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of the target organization.",
        )
    if member.member_role not in {"owner", "admin", "recruiter"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization publishing requires owner, admin, or recruiter role.",
        )
    return org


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
        if not payload.selected_question_slugs:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one question slug is required.")
        valid_slugs = set(
            db.scalars(select(Question.slug).where(Question.is_active.is_(True))).all()
        )
        unknown = [s for s in payload.selected_question_slugs if s not in valid_slugs]
        if unknown:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown or inactive question slug(s): {unknown}",
            )
        plan.selected_question_slugs = payload.selected_question_slugs
    if payload.rubric_weights is not None:
        plan.rubric_weights = _normalize_and_validate_rubric(payload.rubric_weights)

    record_audit_log(
        db,
        action="jd_plan.updated",
        resource_type="jd_interview_plan",
        actor_user_id=user.id,
        organization_id=plan.organization_id,
        resource_id=plan.id,
    )
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


def approve_jd_plan(
    db: Session,
    user: User,
    plan_id: str,
) -> dict[str, Any]:
    plan = db.scalar(select(JobDescriptionPlan).where(JobDescriptionPlan.id == plan_id))
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="JD plan not found.")
    if plan.organization_id:
        _assert_recruiter_org_publisher(db, user, plan.organization_id)
    elif plan.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to approve this JD plan.")

    plan.status = "APPROVED"
    plan.approved_by_user_id = user.id
    record_audit_log(
        db,
        action="jd_plan.approved",
        resource_type="jd_interview_plan",
        actor_user_id=user.id,
        organization_id=plan.organization_id,
        resource_id=plan.id,
    )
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
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="JD plan not found.")

    if publish_to_org_id:
        org = _assert_recruiter_org_publisher(db, user, publish_to_org_id)
        if plan.user_id != user.id and plan.organization_id != org.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to publish this JD plan.")

        validated_rubric = _normalize_and_validate_rubric(plan.rubric_weights or {})
        assessment = RecruiterAssessment(
            organization_id=org.id,
            created_by_user_id=user.id,
            title=plan.title,
            job_role=plan.detected_role,
            interview_type=plan.interview_type,
            difficulty=plan.recommended_difficulty,
            duration_minutes=plan.recommended_duration_minutes,
            custom_rubric=validated_rubric,
            question_slugs=plan.selected_question_slugs,
        )
        db.add(assessment)
        db.flush()
        plan.status = "PUBLISHED"
        plan.organization_id = org.id
        plan.approved_by_user_id = plan.approved_by_user_id or user.id
        plan.published_assessment_id = assessment.id
        record_audit_log(
            db,
            action="jd_plan.published_to_organization",
            resource_type="recruiter_assessment",
            actor_user_id=user.id,
            organization_id=org.id,
            resource_id=assessment.id,
            metadata={"jd_plan_id": plan.id, "question_slugs": plan.selected_question_slugs},
        )
        db.commit()
        return {"plan": _serialize_plan(plan), "published_assessment_id": assessment.id}

    if plan.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JD plan not owned by user.")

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


def run_jd_extraction_benchmark(db: Session, user: User) -> dict[str, Any]:
    """Benchmarks JD extraction against manually annotated unseen job descriptions (`jd_extraction_benchmark.json`)."""
    settings = get_settings()
    bench_path = settings.datasets_dir / "evaluation-benchmarks" / "jd_extraction_benchmark.json"
    dataset = json.loads(bench_path.read_text(encoding="utf-8"))
    cases = dataset["cases"]

    role_correct = 0
    seniority_correct = 0
    recalls: list[float] = []
    prefix_hits = 0
    case_results: list[dict[str, Any]] = []

    for c in cases:
        plan = analyze_job_description(
            db,
            user,
            JDAnalyzeRequest(title=c["title"], raw_jd_text=c["raw_jd_text"]),
        )
        r_ok = plan["detected_role"] == c["expected_role"]
        s_ok = plan["seniority_level"] == c["expected_seniority"]
        if r_ok:
            role_correct += 1
        if s_ok:
            seniority_correct += 1

        extracted_ids = {
            e["competency_id"]
            for e in plan["competency_evidence"]
            if e["priority"] == "mandatory"
        }
        expected_ids = set(c["expected_mandatory_competency_ids"])
        recall = len(extracted_ids & expected_ids) / max(len(expected_ids), 1)
        recalls.append(recall)

        mapped_codes = [
            m["question_code"]
            for m in plan["competency_coverage"].get("question_competency_map", [])
        ]
        p_ok = any(
            any(code.startswith(pref) for pref in c["expected_question_prefixes"])
            for code in mapped_codes
        )
        if p_ok:
            prefix_hits += 1

        case_results.append(
            {
                "case_id": c["case_id"],
                "detected_role": plan["detected_role"],
                "expected_role": c["expected_role"],
                "seniority_level": plan["seniority_level"],
                "expected_seniority": c["expected_seniority"],
                "mandatory_competency_recall": round(recall, 3),
                "selected_question_codes": mapped_codes,
                "coverage_ratio": plan["competency_coverage"].get("coverage_ratio", 0.0),
                "domain_question_match": p_ok,
            }
        )

    n = max(len(cases), 1)
    return {
        "cases_evaluated": len(cases),
        "role_accuracy": round(role_correct / n, 4),
        "seniority_accuracy": round(seniority_correct / n, 4),
        "mean_mandatory_competency_recall": round(sum(recalls) / n, 4),
        "semantic_question_domain_accuracy": round(prefix_hits / n, 4),
        "cases": case_results,
    }
