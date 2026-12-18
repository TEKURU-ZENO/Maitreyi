# ADR 003: Modular 5-Component AI Interviewer & Three-Layer Identity-Blind Evaluator

## Status
Accepted (Phases 04 & 06)

## Context
Conducting an adaptive interview and judging candidate performance require separate responsibilities, strict guardrails against prompt injection or hidden-test disclosure, and traceable evidence for every rubric score.

## Decisions
1. **Modular AI Interviewer (`app/modules/interviewer/`):**
   - Split into `ContextManager`, `ResponseAnalyzer`, `FollowupGenerator`, and `DecisionEngine`.
   - Hidden test inputs and reference solutions are never injected into interviewer prompts, making hidden-test leakage structurally impossible even under adversarial prompt injection.
2. **Three-Layer Identity-Blind Evaluation (`app/modules/evaluation/`):**
   - **Layer 1 (Deterministic):** Objective test pass rates (public + hidden), runtime, and AST complexity analysis.
   - **Layer 2 (Technical Reasoning) & Layer 3 (Communication):** Candidate PII/emails/names are stripped prior to qualitative analysis to guarantee demographic/name fairness invariance.
   - **Contradiction Detection:** Explicitly flags working code paired with weak or misconceived explanations, and records `EvaluationEvidence` links (`submission_id`, `execution_result_id`, `transcript_id`) for every dimension.
