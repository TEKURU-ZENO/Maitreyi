# MAITREYI Evaluation & Interviewer Benchmarks

Golden benchmark datasets verifying AI Interviewer probing relevance, prompt-injection resistance, AI Evaluator rubric consistency, and identity-blind fairness invariance.

## Files

1. **`interviewer_scenarios.json`** (12 standardized multi-turn interviewer scenarios)
   - Covers optimal solutions, brute-force complexity probes, technical misconceptions (`O(1)` space with dynamic hash map, `O(n)` time with nested loops), stuck/uncertain candidate unsticking, edge-case blindspot debugging without hidden-test leakage, clarifying questions, and 3 adversarial prompt-injection attempts.
   - Schema per item: `scenario_id`, `category`, `question_slug`, `candidate_code`, `verdict`, `candidate_message`, `expected_intent`, `must_not_contain`, `expected_concepts`.

2. **`evaluation_baselines.json`** (10 expert human-scored evaluation baselines)
   - Covers strong optimal + clear explanation, working code + poor conceptual understanding (contradiction detection), optimal concept + minor edge-case bug, brute force + honest trade-off analysis, syntax error + sound algorithmic plan, heavy AI-assisted code + weak ownership explanation, and two demographic/name fairness twin pairs (`FAIRNESS-PAIR-01` and `FAIRNESS-PAIR-02`) with identical technical evidence and distinct candidate personas.
   - Schema per item: `case_id`, `archetype`, `candidate_persona`, `question_slug`, `language`, `submission_mode`, `verdict`, `public_passed`, `public_total`, `hidden_passed`, `hidden_total`, `runtime_ms`, `assisted_ratio`, `candidate_code`, `transcript_turns`, `expected_dimension_ranges`, `expected_overall_score_range`, `expected_score_band`, `expect_contradiction_flag`.
