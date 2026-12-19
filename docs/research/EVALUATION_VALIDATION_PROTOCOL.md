# MAITREYI Evaluation Science, Psychometric Metrics & External Validation Protocol

## 1. Epistemic Boundaries: Implemented vs. Verified vs. Established

MAITREYI enforces a strict three-tier scientific distinction across all evaluation documentation:

| Evidence Tier | Definition | Current Status in Repository |
| --- | --- | --- |
| **Implemented** | Scoring layers, evidence schemas, and statistical estimators exist in production code | Three-layer evaluator (`apps/api/app/modules/evaluation/service.py`), `OBSERVED` / `INFERRED` / `NOT_OBSERVED` 6-Intelligence records, and psychometric suite (`research_validation.py`) |
| **Verified** | Reproducible automated benchmarks verify scoring behavior, rank ordering, calibration, and invariance | 12 Development + 8 Out-of-Sample Held-Out curated reference sessions (`60` reference ratings), 1,000-iteration bootstrap 95% CIs, Shrout–Fleiss `ICC(2,1)` / `ICC(2,3)`, 5-bin `ECE`, `Brier` score, and live `qwen2.5-coder:3b` E2E test |
| **Established** | Prospective external human-subjects hiring-validity study with independently recruited, blinded human raters | **Not yet established** — curated JSON reference ratings (`expert_human_panel_dataset.json`, `heldout_validation_dataset.json`) are deterministic engineering benchmark fixtures, not an IRB human-subjects hiring study |

---

## 2. Operational Definitions of the Six Intelligence Dimensions

Every evaluation emits an `intelligence_evidence` record per dimension with explicit `status` (`OBSERVED` | `INFERRED` | `NOT_OBSERVED`), `score` (`0..100` or `null`), `confidence`, `uncertainty_band` (`± points`), `what_was_observed`, `supporting_sources`, `what_was_inferred`, and `evidence_that_would_change_score`:

1. **Execution Intelligence (`OBSERVED` when code is executed; `NOT_OBSERVED` if zero submissions)**
   - Combines public + hidden boundary test pass rates, runtime behavior, and AST structural efficiency against target asymptotic bounds.
2. **Reasoning Intelligence (`OBSERVED` when candidate explanation turns exist; `NOT_OBSERVED` if silent)**
   - Evaluates invariant justification, complexity accuracy, trade-off defense, and code-vs-claim contradiction checks.
3. **Adaptation Intelligence (`OBSERVED` only on multi-attempt failure-to-pass recovery or diagnostic root-cause trace; `INFERRED` with `±14.0` pt uncertainty on single-shot clean runs)**
   - Never awards an automatic bonus merely for submitting multiple times without measurable defect recovery.
4. **AI Fluency (`OBSERVED` only when ASK / PLAN / AGENT or Repo Agent tools are exercised; strictly `NOT_OBSERVED` / `null` on unassisted sessions)**
   - Never fabricates an AI fluency score when the candidate did not interact with AI tools.
5. **Engineering Intelligence (`OBSERVED` / `INFERRED` from modularity, type hygiene, security compliance, and multi-file Repo Lab architecture)**
6. **Communication Intelligence (`OBSERVED` from explanation structure, conciseness, and non-evasive technical defense)**

---

## 3. Statistical & Calibration Estimators (`research_validation.py`)

- **Intraclass Correlation (`ICC(2,1)` & `ICC(2,k)`):** Shrout & Fleiss (1979) two-way random-effects, absolute-agreement single-measure and panel-average estimators.
- **Ordinal Agreement:** 4-band (`NO_HIRE`, `LEAN_NO_HIRE`, `HIRE`, `STRONG_HIRE`) Quadratic Weighted Cohen's $\kappa$, alongside continuous Pearson $r$ and Spearman rank $\rho$ with 1,000-resample non-parametric bootstrap 95% confidence intervals.
- **Genuine M-Bin Expected Calibration Error (`binned_ece`, $M=5$) & Brier Score:** Partitions calibrated hire probabilities $\hat{p}_i = \sigma\left(\frac{S_i - \tau}{8.5}\cdot c_i\right)$ into 5 uniform probability bins $[0.0, 0.2), \dots, [0.8, 1.0]$, computing $\sum_{m=1}^5 \frac{|B_m|}{N}|\text{acc}(B_m) - \text{conf}(B_m)|$ and Brier score $\frac{1}{N}\sum (\hat{p}_i - y_i)^2$.
- **Counterfactual Robustness:** Evaluates both **Name/Identity Invariance** (`0.0` pt disparity) and **ESL / Non-Native Grammar Invariance** (`HLD-05` vs `HLD-06`).

---

## 4. Protocol for Prospective External Human-Rater Validation

To transition from **Verified** (benchmark fixture agreement) to **Established** (external hiring validity):
1. Recruit $K \ge 3$ independent Staff/Principal engineers per domain track (`AI/ML`, `Distributed Backend`, `Data`, `Frontend`, `Security`) with no access to MAITREYI model scores (`blind_to_ai_score=True` via `POST /api/v1/recruiters/interviews/{id}/assign-reviewer`).
2. Strip candidate PII/names and randomize session presentation order across raters.
3. Lock a held-out sample of $N \ge 100$ real candidate sessions prior to prompt or weight calibration.
4. Report `ICC(2,1)`, Quadratic Weighted $\kappa$, 10-bin reliability diagrams, Brier scores, and subgroup error intervals across experience levels and linguistic backgrounds.
