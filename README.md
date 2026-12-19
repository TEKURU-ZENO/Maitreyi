# MAITREYI — AI Technical Interview Intelligence Platform

> **Beyond answering. Demonstrating intelligence.**  
> Adaptive technical assessment platform engineered to answer one defining question: **Does a candidate genuinely understand the engineering work they produce — including work produced with AI?**

---

## 1. Product Thesis & Five Signature Founder Demonstrations

Conventional coding platforms grade whether submitted code passes test cases. In an era where AI coding assistants generate working boilerplate in seconds, test-case pass rate alone fails to distinguish three fundamentally different engineers:

| Candidate Profile | Code Pass Rate | What Actually Happened | MAITREYI 6-Intelligence Verdict |
| --- | --- | --- | --- |
| **Candidate A** *(Code-Only Memorizer)* | `100%` | Pastes working `O(n)` hash-map code, claims `O(1)` auxiliary space, cannot justify loop invariant | `CODE_ONLY_UNVERIFIED_REASONING` — High Execution (`OBSERVED`), Low Reasoning, Contradiction Flagged |
| **Candidate B** *(AI-Fluent Architect)* | `100%` | Steers `PLAN` + `AGENT` diff proposals on Hybrid RAG RRF, inspects edge cases, and defends `k=60` rank smoothing vs cosine calibration drift | `AI_FLUENT_ARCHITECT` — High Execution, High AI Fluency (`OBSERVED`), High Reasoning & Trade-off Defense |
| **Candidate C** *(Resilient Debugger)* | `v1 Fail -> v2 80%` | Hits boundary bug, iterates `v1 -> v2`, traces `best = nums[0]` all-negative invariant, and diagnoses exact root cause | `RESILIENT_DEBUGGER_AND_REASONER` — High Adaptation (`OBSERVED`) & Reasoning Intelligence (`+17.1` pts over Candidate A) |

### The Five Signature Demonstrations (`/showcase`)
1. **Demo 1 — Adaptive AI/ML Interview:** Live Transformer (`AIML-002`) & LoRA (`AIML-003`) technical probing grounded in question-specific reasoning rubrics and code-vs-claim contradiction checks.
2. **Demo 2 — Secure Agentic Repository Challenge:** Multi-file Git workspaces across 4 tracks (`AI/ML`, `Backend`, `Frontend`, `Systems`) with read-only server-trusted `tests/`, optimistic `base_file_sha256` concurrency guards (`409 Conflict` on stale patches), and disposable container execution.
3. **Demo 3 — Candidate A vs. B vs. C Comparison:** Side-by-side scorecards separating `OBSERVED`, `INFERRED` (with `±` uncertainty bands), and `NOT_OBSERVED` intelligence dimensions.
4. **Demo 4 — Ontology-Driven JD-to-Interview Creation:** Normalized 14-node competency ontology extracting verbatim JD evidence quotes, semantic question coverage matrices, approval state (`DRAFT -> APPROVED -> PUBLISHED`), and org-scoped RBAC.
5. **Demo 5 — Evaluation Evidence & Psychometric Benchmark:** `ICC(2,1)` / `ICC(2,3)`, 4-band Quadratic Weighted Cohen's $\kappa$, 5-bin `ECE`, `Brier` score, 1,000-bootstrap 95% CIs, out-of-sample held-out split, and explicit methodology limitations.

---

## 2. System & Security Architecture

```mermaid
flowchart TD
    subgraph Client["Next.js 15 App Router Platform (apps/web)"]
        Showcase["5-Demo Founder Showcase (/showcase)"]
        JDUI["Ontology JD-to-Interview Builder (/jd-builder)"]
        Room["Live 3-Panel Interview Room (Monaco + Consent Controls)"]
        RepoIDE["Multi-File Agentic Git Repo IDE (/repo-lab)"]
        Scorecard["Observed/Inferred 6-Intelligence Scorecard & Hash-Verified Replay"]
        RecruiterUI["Multi-Tenant Recruiter & Blind Review Console (/recruiter)"]
    end

    subgraph Gateway["FastAPI Modular Monolith & Realtime Gateway (apps/api)"]
        Auth["PBKDF2 + Refresh Family Reuse Detection + Atomic 60s Single-Use WS Tickets + demo_sandbox Isolation"]
        Orch["13-State Orchestrator · SHA-256 Hash-Chained Event Store"]
        JDEngine["14-Node Competency Ontology · JD Quote Extractor · Org RBAC"]
        Integrity["Trust-Classified Telemetry (SERVER_AUTHORITATIVE vs UNVERIFIED_CLIENT_TELEMETRY)"]
    end

    subgraph Intelligence["Three Independent Forms of Intelligence"]
        Exec["1. Execution Intelligence\nAST Guard · Hardened Judge0 (internal:true) · Disposable Container Repo Runner (--network=none --read-only)"]
        Interviewer["2. Interview Intelligence\nQuestion Reasoning Rubrics -> Contradiction/Silence Analyzer -> Non-Repetitive Probe Generator"]
        Evaluator["3. Evaluation Intelligence\nSeparated Deterministic Metrics vs Identity-Blind Model Judgments + Observed/Inferred/Not-Observed Records"]
    end

    subgraph LLMTiers["Failover-Resilient AI Runtime (/api/v1/observability/llm-status)"]
        Cloud["Tier 1: Cloud OpenAI / Gemini / Groq (Qwen3) / Moonshot Kimi"]
        Local["Tier 2: Automatic Failover to Local Ollama -> LM Studio (Qwen 2.5 Coder / Kimi)"]
        Heuristic["Tier 3: Disclosed Heuristic Safety Net + Per-Provider Circuit Breakers & Per-Turn Attribution"]
    end

    Client <-->|"REST + Sec-WebSocket-Protocol Ticket"| Gateway
    Gateway --> Exec
    Gateway --> Interviewer
    Gateway --> Evaluator
    Interviewer --> LLMTiers
    Evaluator --> LLMTiers
    JDEngine --> LLMTiers
```

---

## 3. Epistemic Honesty: Implemented vs. Verified vs. Established

| Subsystem | Implemented | Verified (Automated CI / Reproducible Run) | Established (Production / Hiring Scope Qualification) |
| --- | --- | --- | --- |
| **Multi-Provider AI Failover** | Cloud $\rightarrow$ Ollama $\rightarrow$ LM Studio $\rightarrow$ Heuristic chain, circuit breakers, Pydantic schema validation, per-turn `ai_attribution` | Simulated outage & malformed-JSON failover tests + live local `qwen2.5-coder:3b` E2E run (`docs/testing/LIVE_QWEN_E2E_VERIFICATION.md`) | Hosted GitHub Actions runs deterministic `heuristic` mode when no cloud secret or Ollama GPU runner is attached |
| **Repository Execution Sandbox** | Disposable Docker runner (`--network=none --cap-drop=ALL --read-only --pids-limit=64 --memory=256m`), symlink/quota guards, server-trusted read-only `tests/`, `409` stale-patch guard | 23 Pytest suites verify `403` on `tests/` tampering, `503` host-exec block in production mode, and `409` on stale agent patches | Public untrusted SaaS deployments should pair disposable containers with `gVisor` or Firecracker microVMs |
| **Demo & Multi-Tenant Security** | Production feature-flag gate, authenticated `/demo/reset`, `scope=demo_sandbox` tenant isolation, atomic SQL `UPDATE` single-use WS tickets, org RBAC (`owner`/`admin`/`recruiter`/`reviewer`) | 6-thread concurrent WS ticket race test (strictly `1` winner), cross-org `403` tests, and static container/secret audit | Enterprise SAML/OIDC SSO & ATS webhooks are defined at contract level (`GET /recruiters/organizations/{id}/integrations`) |
| **6-Intelligence Evaluation & Psychometrics** | Separated `deterministic_metrics` vs `model_judgments`, `OBSERVED` / `INFERRED` / `NOT_OBSERVED` evidence records (`AI Fluency = null` when AI unused) | `12` Dev + `8` Out-of-Sample Held-Out sessions (`60` reference ratings), `ICC(2,1)`, Weighted $\kappa$, 5-bin `ECE`, `Brier`, 1,000-bootstrap 95% CIs | **Curated reference benchmark fixture** — not yet an external IRB human-subjects hiring-validity study (`docs/research/EVALUATION_VALIDATION_PROTOCOL.md`) |

---

## 4. Psychometric & Statistical Benchmark Results (`N = 20` Sessions, `60` Reference Ratings)

`apps/api/app/benchmarks/research_validation.py` evaluates MAITREYI across **12 Development sessions** (`expert_human_panel_dataset.json`) and **8 Out-of-Sample Held-Out Multi-Role sessions** (`heldout_validation_dataset.json` — never used to tune rubric coefficients):

| Statistical Estimator | Target Gate | Measured Combined (`N=20`) | Out-of-Sample Held-Out (`N=8`) |
| --- | --- | --- | --- |
| **Reference Panel `ICC(2,1)` / `ICC(2,3)`** *(Shrout–Fleiss absolute)* | $\ge 0.90$ | **`0.9937` / `0.9979`** | — |
| **Continuous Pearson $r$** *(1,000-bootstrap 95% CI)* | $r \ge 0.85$ | **`0.9705`** (`[0.8695, 0.9971]`) | **`0.9372`** |
| **Spearman Rank $\rho$** *(1,000-bootstrap 95% CI)* | $\rho \ge 0.85$ | **`0.8656`** (`[0.6024, 0.9679]`) | `0.5000` *(tight 88–93 cluster)* |
| **4-Band Quadratic Weighted Cohen's $\kappa$** | $\kappa \ge 0.85$ | **`0.9796`** | **`0.9444`** |
| **Mean Absolute Error** *(1,000-bootstrap 95% CI)* | $\le 8.0$ pts | **`3.99` pts** (`[2.31, 6.61]`) | **`5.22` pts** |
| **Hire / No-Hire Consensus $F_1$** | $F_1 \ge 0.85$ | **`0.9677`** (`TP=15, TN=4, FP=1, FN=0`) | **`0.9231`** |
| **5-Bin Expected Calibration Error (`binned_ece`) & Brier Score** | $\text{ECE} \le 0.18$ | **`0.1181` ECE / `0.0522` Brier** | `0.1513` ECE / `0.0746` Brier |
| **ESL / Non-Native Grammar Counterfactual ($\Delta$)** | $\le 4.0$ pts | **`0.10` pts** | **`0.10` pts** |
| **Name / Identity Twin Disparity ($\Delta$)** | `0.0000` pts | **`0.0000` pts** | — |
| **Unassisted `AI Fluency` Marked `NOT_OBSERVED` (`null`)** | `100%` | **`100%` (`19/19` unassisted)** | **`100%`** |

> **Important Scientific Qualification:** Reference ratings in `datasets/evaluation-benchmarks/*.json` are predefined rubric-anchor fixtures verifying mathematical calibration, archetype separation, and phrasing invariance. Establishing real-world predictive hiring validity requires running the blinded multi-rater protocol documented in [EVALUATION_VALIDATION_PROTOCOL.md](docs/research/EVALUATION_VALIDATION_PROTOCOL.md).

---

## 5. Quick Start & Live AI Configuration

### 1. Start the Backend (`apps/api`)
```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
alembic upgrade head
python -m app.scripts.seed_questions
uvicorn app.main:app --reload --port 8000
```

### 2. Configure Cloud OR Automatic Local Qwen / Kimi Failover
MAITREYI resolves and fails over across providers automatically (`LLM_PROVIDER=auto` in `apps/api/.env`):
- **Tier 1 — Cloud APIs (set any key in `apps/api/.env`):** `OPENAI_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY` (`qwen/qwen3-32b`), or `MOONSHOT_API_KEY` (`kimi-k2-0711-preview`).
- **Tier 2 — Zero-Key Local LLM Failover (`Ollama` $\rightarrow$ `LM Studio`):**
  ```powershell
  ollama pull qwen2.5-coder:3b
  ```
  If cloud credentials are absent or experience an outage, MAITREYI automatically fails over to local `Ollama` (`http://localhost:11434`), then `LM Studio` (`http://localhost:1234/v1`), and finally the disclosed heuristic safety net, recording exact `ai_attribution` on every turn.

### 3. Start the Frontend & Run the Five Demonstrations (`apps/web`)
```powershell
pnpm install
pnpm --dir apps/web run dev
```
Open `http://localhost:3000` and click **"Launch Instant Founder Demo (Zero Setup)"** to walk through Demos 1–5 on `/showcase`.

### 4. Run Full Verification, Security Audit, Backup Drill & Browser E2E
```powershell
cd apps/api
python -m app.scripts.security_and_container_audit
python -m app.scripts.backup_and_restore_drill
pytest -v
```

---

## 6. Architecture, Research & Operations Documentation

- **Evaluation Science & External Validation Protocol:** [docs/research/EVALUATION_VALIDATION_PROTOCOL.md](docs/research/EVALUATION_VALIDATION_PROTOCOL.md)
- **Production Deployment, Container Sandbox & Incident Runbook:** [docs/operations/DEPLOYMENT_AND_RUNBOOK.md](docs/operations/DEPLOYMENT_AND_RUNBOOK.md)
- **Reproducible Live Local Qwen (`qwen2.5-coder:3b`) E2E Evidence:** [docs/testing/LIVE_QWEN_E2E_VERIFICATION.md](docs/testing/LIVE_QWEN_E2E_VERIFICATION.md)
