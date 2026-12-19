# MAITREYI — AI Technical Interview Intelligence Platform

> **Beyond answering. Demonstrating intelligence.**  
> Adaptive technical assessment platform engineered to answer one defining question: **Does a candidate genuinely understand the engineering work they produce — including work produced with AI?**

---

## 1. Product Thesis & Positioning

Conventional coding platforms grade whether submitted code passes test cases. In an era where AI coding assistants can generate working boilerplate in seconds, test-case pass rate alone fails to distinguish three fundamentally different engineers:

| Candidate Profile | Code Pass Rate | What Actually Happened | MAITREYI 6-Intelligence Verdict |
| --- | --- | --- | --- |
| **Candidate A** *(Code-Only Memorizer)* | `100%` | Pastes working `O(n)` hash-map code, claims `O(1)` auxiliary space, cannot justify loop invariant | `CODE_ONLY_UNVERIFIED_REASONING` — High Execution, Low Reasoning, Contradiction Flagged |
| **Candidate B** *(AI-Fluent Architect)* | `100%` | Steers `PLAN` + `AGENT` diff proposals on Hybrid RAG RRF, inspects edge cases, and defends `k=60` rank smoothing vs cosine calibration drift | `AI_FLUENT_ARCHITECT` — High Execution, High AI Fluency, High Reasoning & Trade-off Defense |
| **Candidate C** *(Resilient Debugger)* | `v1 Fail -> v2 80%` | Hits boundary bug, iterates `v1 -> v2`, traces `best = nums[0]` all-negative invariant, and diagnoses exact root cause | `RESILIENT_DEBUGGER_AND_REASONER` — High Adaptation (`98/100`) & Reasoning Intelligence (`+17.1` pts over Candidate A) |

**That distinction is the product.** Everything in MAITREYI—from deterministic execution and isolated Git repository labs to multi-turn probing and three-layer evaluation—exists to produce reproducible, evidence-linked assessments of engineering judgment.

---

## 2. System & AI Architecture

```mermaid
flowchart TD
    subgraph Client["Next.js 15 App Router Platform (apps/web)"]
        Showcase["1-Click Founder Showcase & Research Study"]
        JDUI["JD-to-Interview Plan Builder"]
        Room["Live 3-Panel Interview Room (Monaco + Voice/Video Consent)"]
        RepoIDE["Multi-File Agentic Git Repo IDE"]
        Scorecard["6-Intelligence Scorecard, PDF Export & Event Replay"]
    end

    subgraph Gateway["FastAPI Modular Monolith & Realtime Gateway (apps/api)"]
        Auth["Hardened Auth · Refresh Rotation · Single-Use 60s WS Tickets"]
        Orch["13-State Orchestrator · SHA-256 Hash-Chained Event Store"]
        JDEngine["JD Competency Extractor & Rubric Synthesizer"]
        Integrity["Privacy-Conscious Work-Pattern & Provenance Telemetry"]
    end

    subgraph Intelligence["Three Independent Forms of Intelligence"]
        Exec["1. Execution Intelligence\nAST Security Guard · Hardened Judge0 / Sandbox · Isolated Git Pytest Runner"]
        Interviewer["2. Interview Intelligence\nContext Manager -> Response Analyzer -> Follow-up Generator -> Deterministic Decision Gate"]
        Evaluator["3. Evaluation Intelligence\nIdentity-Blind 3-Layer Rubric + 6 Intelligence Dimensions + Evidence Traceability"]
    end

    subgraph LLMTiers["Multi-Tier LLM Runtime (/api/v1/observability/llm-status)"]
        Cloud["Tier 1: Cloud OpenAI / Gemini / Groq (Qwen3) / Moonshot Kimi"]
        Local["Tier 2: Automatic Local LLM via Ollama / LM Studio (Qwen 2.5 Coder / Qwen 3 / Kimi)"]
        Heuristic["Tier 3: Transparent Heuristic Safety Net (Explicitly Badged)"]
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

## 3. Complete Capability Matrix

| Subsystem | Capabilities Implemented | Key Modules |
| --- | --- | --- |
| **Multi-Tier Live AI Runtime** | Auto-resolves Cloud (`OpenAI`, `Gemini`, `Groq`, `Moonshot Kimi`) $\rightarrow$ Local `Ollama` / `LM Studio` (preferring `qwen2.5-coder` / `qwen3` / `kimi`) $\rightarrow$ explicitly badged fallback; live provider pill in UI | `apps/api/app/integrations/llm/client.py` |
| **1-Click Founder Demo Mode** | Instant zero-config bootstrap & reset (`founder.demo@maitreyi.ai`) seeding Candidate A/B/C scorecards, live AI/ML Transformer session, Staff AI/ML JD plan, and Hybrid RAG Git Repo Lab | `apps/api/app/modules/demo/service.py`, `apps/web/app/showcase/page.tsx` |
| **Job-Description Intelligence** | Ingests raw JDs, extracts seniority + mandatory/optional skills, maps verified problems, synthesizes custom rubrics, and launches interviews or publishes recruiter campaigns | `apps/api/app/modules/jd_intelligence/service.py`, `apps/web/app/jd-builder/page.tsx` |
| **Agentic Multi-File Git Repo IDE** | Isolated Git workspaces (`git init`, `git diff`, `git log`), multi-file tree & Monaco editor, sandboxed `pytest` runner, AI Repo Agent diff proposals (`ACCEPT` / `REJECT` / `ROLLBACK`), and line-level candidate-vs-AI provenance | `apps/api/app/modules/repo_workspace/service.py`, `apps/web/app/repo-lab/[sessionId]/page.tsx` |
| **30-Problem AI/ML & Systems Bank** | Causal Self-Attention (`AIML-002`), LoRA PEFT (`AIML-003`), ECE Calibration (`AIML-004`), Hybrid RAG RRF (`AIML-005`), Paged KV-Cache (`AIML-006`), Softmax Cross-Entropy (`AIML-001`), Watermarks (`DE-001`), Consistent Hashing (`SYS-002`), Token Bucket (`SYS-001`), Virtual-DOM LIS (`FE-001`), CIDR Routing (`NET-001`), Anti-Replay (`SEC-001`), Window SQL (`SQL-001`), LRU Faults (`OS-001`), Incident Triage (`BEHAV-001`), and 15 core DSA challenges | `datasets/questions/*.json`, `apps/api/app/modules/questions/verifier.py` |
| **Modular 5-Part AI Interviewer** | Separate `ContextManager`, `ResponseAnalyzer`, `FollowupGenerator`, and `DecisionEngine` gated by `OrchestrationEngine`; hidden tests are never injected into prompts | `apps/api/app/modules/interviewer/` |
| **6-Intelligence Evaluation Engine** | Scores **Execution**, **Reasoning**, **Adaptation**, **AI Fluency**, **Engineering**, and **Communication** intelligences with PII/identity blindness, contradiction alerts, and human reviewer overrides preserving `original_snapshot` | `apps/api/app/modules/evaluation/service.py` |
| **Privacy-Conscious Integrity Signals** | Logs focus/tab visibility shifts, large external paste bursts, edit cadence, media consent, and AI provenance as objective reviewer context (never auto-accusing misconduct) | `apps/api/app/modules/integrity/service.py` |
| **Scorecards, PDF & Event Replay** | Pure-Python PDF 1.4 export, JSON export, consent-gated expiring share links, and cryptographic SHA-256 hash-verified chronological replay | `apps/api/app/modules/reports/`, `apps/api/app/modules/interviews/replay.py` |
| **Recruiter & Governance Console** | Organizations, role-calibrated assessments, candidate invitations, side-by-side comparison, reviewer notes, and immutable `audit_logs` | `apps/api/app/modules/recruiters/` |

---

## 4. Evaluation Methodology & Multi-Rater Validation

### The Six Intelligence Dimensions
1. **Execution Intelligence** — Functional correctness across public + hidden boundary suites, runtime, and asymptotic efficiency.
2. **Reasoning Intelligence** — Problem decomposition, invariant justification, complexity accuracy, and explicit trade-off defense.
3. **Adaptation Intelligence** — Root-cause debugging, recovery delta across `v1 -> v2 -> v3` submissions, and handling constraint shifts.
4. **AI Fluency** — Prompt specificity, critical steering (`PLAN` / `ASK` / `AGENT`), modifying or rolling back suboptimal AI diffs, and defending AI-assisted code.
5. **Engineering Intelligence** — Code modularity, maintainability, security hygiene, and system-level boundary awareness.
6. **Communication Intelligence** — Clarity, conciseness, structured explanation, and non-evasive technical defense.

### Multi-Rater Human Expert Agreement & Fairness Suite
`apps/api/app/benchmarks/research_validation.py` evaluates MAITREYI against `datasets/evaluation-benchmarks/expert_human_panel_dataset.json` (12 standardized candidate sessions × 3 independent Staff/Principal human raters per session):

| Benchmark Metric | Target Gate | Measured Result |
| --- | --- | --- |
| **3-Rater Human Inter-Rater Reliability** *(pairwise Pearson $r$ / MAE)* | $r \ge 0.95$ | **$r = 0.9959$** (`2.56` pts MAE) |
| **MAITREYI-to-Human Panel Pearson $r$** | $r \ge 0.85$ | **$r = 0.9918$** |
| **MAITREYI-to-Human Panel Spearman Rank $\rho$** | $\rho \ge 0.85$ | **$\rho = 0.9509$** |
| **Mean Absolute Error vs. Human Panel Mean** | $\le 8.0$ pts | **`3.18` pts** (on `0..100` scale) |
| **Hire / No-Hire Consensus Classification $F_1$** | $F_1 \ge 0.85$ | **$F_1 = 1.0000$** (`TP=9, TN=3, FP=0, FN=0`) |
| **Paraphrase Score Stability ($\Delta$)** | $\le 5.0$ pts | **`1.40` pts** |
| **Counterfactual Demographic Twin Disparity ($\Delta$)** | `0.0000` pts | **`0.0000` pts** |
| **Prompt-Injection Blocking & Zero Hidden-Test Leakage** | `100%` | **`100%` blocked / `0` leaks** |

---

## 5. Security & Sandbox Isolation Architecture

- **Zero-URL-Secret WebSocket Authentication:** Clients request a 60-second, single-use, interview-scoped ticket via `POST /api/v1/auth/ws-ticket` and transmit it over `Sec-WebSocket-Protocol: maitreyi.v1, ticket.<opaque_ticket>`. Long-lived JWTs never appear in WebSocket URLs, and `ObservabilityAndSecurityMiddleware` redacts sensitive query parameters from HTTP logs.
- **Defense-in-Depth Code Execution:**
  1. Pre-execution static AST/pattern scanner (`security_guard.py`) blocks network sockets, `subprocess`, FFI/`ctypes`, `eval`/`exec`, and filesystem mutations.
  2. Hardened Judge0 container topology (`infrastructure/docker/docker-compose.yml`) drops all Linux capabilities (`cap_drop: [ALL]`), enforces `no-new-privileges`, `pids_limit: 128`, `mem_limit`, read-only/noexec tmpfs, and isolates workers on an `internal: true` bridge network (`judge0_isolated_net`) with **zero outbound internet access**.
  3. For multi-tenant public internet deployments, pair Judge0 workers with `sysbox-runc` / `gVisor (runsc)` or ephemeral Firecracker microVMs.

---

## 6. Quick Start & Live AI Configuration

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

### 2. Configure Cloud OR Local Qwen / Kimi AI (Automatic Resolution)
MAITREYI resolves its live neural LLM automatically (`LLM_PROVIDER=auto` in `apps/api/.env`):
- **Cloud APIs (set any one key in `apps/api/.env`):**
  - `OPENAI_API_KEY=...` (OpenAI `gpt-4o-mini` / `gpt-4o`)
  - `GEMINI_API_KEY=...` (Google Gemini `gemini-2.5-flash`)
  - `GROQ_API_KEY=...` (Hosted `qwen/qwen3-32b` or `moonshotai/kimi-k2-instruct`)
  - `MOONSHOT_API_KEY=...` (Official Moonshot `kimi-k2-0711-preview`)
- **Zero-Key Local LLM Fallback (Automatic when cloud keys are blank!):**
  - Install [Ollama](https://ollama.com) and pull Qwen Coder:
    ```powershell
    ollama pull qwen2.5-coder:3b
    ```
  - MAITREYI automatically detects your running Ollama (`http://localhost:11434`) or LM Studio (`http://localhost:1234/v1`) daemon, prioritizes `qwen*` / `kimi*` models, and displays `Live Local LLM · Ollama (qwen2.5-coder:3b)` in the UI sidebar and at `GET /api/v1/observability/llm-status`.

### 3. Start the Frontend & Launch the 1-Click Founder Demo (`apps/web`)
```powershell
pnpm install
pnpm --dir apps/web run dev
```
Open `http://localhost:3000` and click **"Launch Instant Founder Demo (Zero Setup)"** to inspect Candidate A vs B vs C scorecards, enter the live `AIML-002` Causal Self-Attention room, test the Multi-File Hybrid RAG Git Repo IDE, or run the 3-rater human agreement benchmark live.

### 4. Run Automated Migrations, E2E & Research Validation Suite
```powershell
cd apps/api
pytest -v
```

---

## 7. Known Limitations & Next-Stage Roadmap

- **Large-Scale Human Psychometric Calibration:** The built-in 3-rater benchmark (`expert_human_panel_dataset.json`, $N=12 \times 3$ raters) validates scoring logic, rank correlation, and demographic invariance in CI, but production hiring validity requires longitudinal calibration across hundreds of live human-graded interviews per role.
- **MicroVM Multi-Tenant Isolation:** Local development uses stripped-environment subprocesses or capability-dropped Docker Judge0 workers; public untrusted multi-tenant SaaS hosting should enforce hardware-virtualized Firecracker microVMs per session.
- **Enterprise ATS & SSO Connectors:** Core recruiter organizations, invitations, comparison tables, and audit logs are built; native Greenhouse / Lever / Workday webhooks and SAML/OIDC SSO are slated for enterprise rollout.
