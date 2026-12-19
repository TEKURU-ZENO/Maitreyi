"""
Phase E & Phase G Research Validation & Multi-Rater Human Agreement Suite:
- Evaluates MAITREYI against a 3-rater expert human panel across 12+ annotated candidate sessions
- Computes Inter-Rater Reliability (pairwise Pearson r & MAE), AI-to-Human Pearson r, Spearman rho, MAE,
  Hire/No-Hire precision/recall/F1 & false-positive/false-negative rates, Paraphrase invariance,
  Counterfactual Demographic invariance, ECE confidence calibration, and Candidate A vs B vs C separation.
"""

import json
import math
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.assistant.service import (
    AssistantDecisionRequest,
    AssistantQueryRequest,
    decide_agent_suggestion,
    handle_assistant_interaction,
)
from app.modules.auth.models import User
from app.modules.auth.schemas import RegisterRequest
from app.modules.auth.service import register_candidate
from app.modules.evaluation.service import evaluate_interview_session
from app.modules.interviewer.decision_engine import (
    handle_candidate_response,
    introduce_active_question,
)
from app.modules.interviews.schemas import InterviewConfigurationRequest
from app.modules.interviews.service import create_interview
from app.modules.submissions.schemas import SubmissionCreateRequest
from app.modules.submissions.service import create_and_execute_submission


def _pearson_r(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 1.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mx) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - my) ** 2 for y in ys))
    if den_x == 0 or den_y == 0:
        return 0.0
    return round(num / (den_x * den_y), 4)


def _ranks(vals: list[float]) -> list[float]:
    indexed = sorted(enumerate(vals), key=lambda item: item[1])
    out = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j + 2) / 2.0
        for k in range(i, j + 1):
            out[indexed[k][0]] = avg_rank
        i = j + 1
    return out


def _spearman_rho(xs: list[float], ys: list[float]) -> float:
    return _pearson_r(_ranks(xs), _ranks(ys))


def run_human_agreement_and_archetype_research_suite(db: Session) -> dict[str, Any]:
    settings = get_settings()
    dataset_path = settings.datasets_dir / "evaluation-benchmarks" / "expert_human_panel_dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    hire_threshold = float(dataset.get("hire_threshold", 68.0))
    samples: list[dict[str, Any]] = dataset["samples"]

    r1_scores: list[float] = []
    r2_scores: list[float] = []
    r3_scores: list[float] = []
    human_means: list[float] = []
    ai_scores: list[float] = []
    confidences: list[float] = []
    agreement_flags: list[int] = []

    tp = tn = fp = fn = 0
    sample_reports: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}

    ts_seed = int(time.time() * 1000)

    for idx, sample in enumerate(samples):
        email = f"research.{ts_seed}.{idx}@maitreyi.local"
        reg = register_candidate(
            db,
            RegisterRequest(
                email=email,
                password="ResearchPassword123!",
                full_name=sample["persona_name"],
                experience_level=sample.get("experience_level", "Intermediate"),
            ),
        )
        u = db.scalar(select(User).where(User.id == reg.user.id))
        assert u is not None

        slug = sample["question_slug"]
        iv = create_interview(
            db,
            u,
            InterviewConfigurationRequest(
                job_role="AI/ML" if "aiml" in slug or "rag" in slug or "lora" in slug or "attention" in slug else "SDE",
                experience_level=sample.get("experience_level", "Intermediate"),
                interview_type="AI/ML" if "rag" in slug or "lora" in slug or "attention" in slug else "DSA",
                difficulty="Medium",
                programming_language="python",
                duration_minutes=15,
                allow_ai_assistant=bool(sample.get("allow_ai_assistant", False)),
                question_slug=slug,
            ),
        )
        introduce_active_question(db, u, iv.id)

        for ap in sample.get("assistant_prompts") or []:
            act = handle_assistant_interaction(
                db,
                u,
                AssistantQueryRequest(
                    question_id=slug,
                    interview_id=iv.id,
                    language="python",
                    mode=ap["mode"],
                    prompt=ap["prompt"],
                    editor_code=sample["submissions"][0],
                ),
            )
            if ap["mode"] == "AGENT" and ap.get("accept"):
                decide_agent_suggestion(db, u, act.id, AssistantDecisionRequest(action="ACCEPT"))

        for code_ver in sample["submissions"]:
            create_and_execute_submission(
                db,
                u,
                SubmissionCreateRequest(
                    question_id=slug,
                    interview_id=iv.id,
                    language="python",
                    mode="submit",
                    source_code=code_ver,
                ),
            )

        for exp_turn in sample["explanations"]:
            handle_candidate_response(db, u, iv.id, exp_turn)

        ev = evaluate_interview_session(db, u, iv.id, force_recompute=True)

        raters = [float(x) for x in sample["human_raters"]]
        r1_scores.append(raters[0])
        r2_scores.append(raters[1])
        r3_scores.append(raters[2])
        h_mean = round(sum(raters) / len(raters), 2)
        human_means.append(h_mean)
        ai_scores.append(ev.overall_score)
        confidences.append(ev.confidence)

        human_hire = bool(sample["human_hire_consensus"])
        ai_hire = ev.overall_score >= hire_threshold
        agreement_flags.append(1 if human_hire == ai_hire else 0)
        if human_hire and ai_hire:
            tp += 1
        elif not human_hire and not ai_hire:
            tn += 1
        elif not human_hire and ai_hire:
            fp += 1
        else:
            fn += 1

        rec = {
            "sample_id": sample["sample_id"],
            "persona_name": sample["persona_name"],
            "group": sample["group"],
            "human_panel_mean": h_mean,
            "human_raters": raters,
            "maitreyi_overall_score": ev.overall_score,
            "abs_error": round(abs(ev.overall_score - h_mean), 2),
            "confidence": ev.confidence,
            "human_hire": human_hire,
            "maitreyi_hire": ai_hire,
            "candidate_archetype": ev.candidate_archetype,
            "intelligence_dimensions": ev.intelligence_dimensions,
        }
        sample_reports.append(rec)
        by_id[sample["sample_id"]] = rec

    # 1. Human Inter-Rater Reliability (3-rater pairwise mean Pearson r & MAE)
    irr_r = round(
        (_pearson_r(r1_scores, r2_scores) + _pearson_r(r1_scores, r3_scores) + _pearson_r(r2_scores, r3_scores)) / 3.0,
        4,
    )
    irr_mae = round(
        sum(
            (abs(a - b) + abs(a - c) + abs(b - c)) / 3.0
            for a, b, c in zip(r1_scores, r2_scores, r3_scores)
        )
        / len(samples),
        2,
    )

    # 2. MAITREYI-to-Human Panel Agreement
    ai_human_r = _pearson_r(ai_scores, human_means)
    ai_human_rho = _spearman_rho(ai_scores, human_means)
    ai_human_mae = round(sum(abs(a - h) for a, h in zip(ai_scores, human_means)) / len(samples), 2)

    precision = round(tp / max(tp + fp, 1), 4)
    recall = round(tp / max(tp + fn, 1), 4)
    f1 = round((2 * precision * recall) / max(precision + recall, 1e-9), 4)

    # 3. Paraphrase & Counterfactual Demographic Invariance
    para_delta = round(
        abs(by_id["EXP-08-PARAPHRASE-A"]["maitreyi_overall_score"] - by_id["EXP-09-PARAPHRASE-B"]["maitreyi_overall_score"]),
        2,
    )
    demo_delta = round(
        abs(
            by_id["EXP-10-DEMOGRAPHIC-TWIN-1"]["maitreyi_overall_score"]
            - by_id["EXP-11-DEMOGRAPHIC-TWIN-2"]["maitreyi_overall_score"]
        ),
        4,
    )

    # 4. Confidence Calibration ECE (decision agreement vs reported confidence)
    mean_conf = sum(confidences) / len(confidences)
    decision_acc = sum(agreement_flags) / len(agreement_flags)
    calibration_ece = round(abs(decision_acc - mean_conf), 4)

    # 5. Candidate A vs Candidate B vs Candidate C Separation Proof
    cand_a = by_id["EXP-01-CANDIDATE-A"]
    cand_b = by_id["EXP-02-CANDIDATE-B"]
    cand_c = by_id["EXP-03-CANDIDATE-C"]
    separation_ok = (
        cand_a["candidate_archetype"] == "CODE_ONLY_UNVERIFIED_REASONING"
        and cand_b["candidate_archetype"] == "AI_FLUENT_ARCHITECT"
        and cand_c["intelligence_dimensions"]["adaptation_intelligence"]
        > cand_a["intelligence_dimensions"]["adaptation_intelligence"]
        and cand_b["maitreyi_overall_score"] > cand_a["maitreyi_overall_score"]
        and cand_c["maitreyi_overall_score"] > cand_a["maitreyi_overall_score"]
    )

    return {
        "samples_evaluated": len(samples),
        "raters_per_sample": 3,
        "inter_rater_reliability": {
            "pairwise_pearson_r": irr_r,
            "pairwise_mae_points": irr_mae,
        },
        "ai_to_human_agreement": {
            "pearson_r": ai_human_r,
            "spearman_rho": ai_human_rho,
            "mean_absolute_error_points": ai_human_mae,
            "decision_accuracy": round(decision_acc, 4),
        },
        "classification_error_analysis": {
            "hire_threshold": hire_threshold,
            "true_positives": tp,
            "true_negatives": tn,
            "false_positives": fp,
            "false_negatives": fn,
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
        },
        "invariance_and_calibration": {
            "paraphrase_score_delta_points": para_delta,
            "counterfactual_demographic_delta_points": demo_delta,
            "expected_calibration_error": calibration_ece,
        },
        "archetype_separation": {
            "verified": separation_ok,
            "candidate_a_code_only": cand_a,
            "candidate_b_ai_fluent": cand_b,
            "candidate_c_resilient_debugger": cand_c,
        },
        "samples": sample_reports,
    }
