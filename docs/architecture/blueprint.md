# MAITREYI — Complete Engineering & Development Blueprint

> **Product Identity:** AI Technical Interview Intelligence Platform  
> **Tagline:** Beyond answering. Demonstrating intelligence.  
> **Core Thesis:** Evaluate not only what a candidate knows, but how they think, solve, explain, and adapt.

---

## 1. Product Vision & Scope

MAITREYI conducts structured technical interviews, observes how candidates solve problems, probes their reasoning, challenges engineering trade-offs, and produces defensible, evidence-backed assessments.

### Primary Actors
1. **Candidate** — Solves coding challenges and explains architectural/algorithmic reasoning.
2. **AI Interviewer** — Conducts contextual questioning and adapts probes dynamically.
3. **AI Evaluator** — Measures performance independently against a structured rubric with traceable evidence.

### MVP Capability Matrix
| Capability | Initial Scope |
| --- | --- |
| DSA interviews | Yes |
| Coding editor (Monaco) | Yes |
| Multiple languages (Python, JS, Java, C++) | Yes |
| AI interviewer & dynamic follow-ups | Yes |
| Safe code execution (Judge0 / isolated worker) | Yes |
| Evidence-backed technical evaluation | Yes |
| Structured interview transcript & replay | Yes |
| Performance report | Yes |
| AI coding assistant (ASK / PLAN / AGENT) | Phase 2 |
| Video/avatar or voice interviewer | Post-MVP |
| Recruiter management portal | Future expansion |

---

## 2. System Architecture

MAITREYI adopts a **Modular Monolith** backend paired with a Next.js App Router frontend:

- **Presentation Layer:** Next.js (App Router), TypeScript, Tailwind CSS, Monaco Editor, Framer Motion
- **API & Realtime Layer:** FastAPI, Pydantic v2, REST (`/api/v1/*`), WebSockets (`/ws/interviews/{interview_id}`), JWT / Supabase-compatible Auth
- **Application Modules:**
  1. `auth` & `candidates` — Authentication & Candidate Management
  2. `interviews` — Interview Configuration & Session Snapshots
  3. `questions` — Verified Question Repository, Test Suites, Reference Solutions
  4. `orchestration` — Server-Authoritative Interview State Machine & Append-Only Events
  5. `interviewer` — Context Manager, Response Analyzer, Follow-up Generator
  6. `transcripts` — Ordered Historical Record & Evidence Anchors
  7. `submissions` — Immutable Code Submission Versioning & Draft Auto-Save
  8. `execution` — Judge0 Adapter & Isolated Sandbox Test Runner
  9. `evaluation` — Deterministic + Qualitative Rubric Scoring & Evidence Mapping
  10. `reports` — Performance Analytics, Replay Payload & Export
- **Data Layer:** PostgreSQL (SQLAlchemy 2.0 + Alembic), Redis (queue/cache)
- **Execution Layer:** Judge0 CE + Isolated Local Sandbox Provider (for zero-friction local dev & CI)

---

## 3. Core Forms of Intelligence

1. **Execution Intelligence** — *Does the solution actually work?* (Deterministic test runner, runtime/memory metrics, hidden test isolation)
2. **Interview Intelligence** — *Does the candidate understand what they are doing?* (Contextual probes on complexity, trade-offs, and edge cases; deterministic orchestration gatekeeper)
3. **Evaluation Intelligence** — *What does the evidence demonstrate?* (Rubric-weighted scoring strictly linked to submission IDs, execution results, and transcript turns)

---

## 4. Database Architecture

Core relational tables (UUID primary keys, UTC timestamps, append-only event log, strict hidden-test separation):
- `users`, `candidate_profiles`, `candidate_skills`, `candidate_preferences`
- `questions`, `question_versions`, `test_cases`, `reference_solutions`
- `interviews`, `interview_questions`, `interview_events`
- `workspace_drafts`, `submissions`, `execution_results`
- `transcripts`, `evaluations`, `evaluation_evidence`, `reports`

---

## 5. Development Milestones & Gates

- **Sprint 1 (Foundation & Coding Vertical Slice):** Monorepo, Next.js + FastAPI, PostgreSQL + SQLAlchemy + Alembic, Supabase-compatible Auth, Question Bank + seeded verified DSA problem(s), Monaco Workspace, Submission Versioning, Judge0 Execution Engine, and automated test suite.
- **Milestone 1 (G1–G2):** Candidate Auth, Profile, Configuration Engine, Dashboard, Verified Question Bank.
- **Milestone 2 (G3–G4):** Monaco Workspace persistence, Judge0 sandboxed execution & hidden test orchestration.
- **Milestone 3 (G5–G6):** Server-authoritative state machine, WebSocket events, Context-aware AI Interviewer.
- **Milestone 4 (G7–G8):** Three-layer Evaluation Engine, Performance Report, and Interview Replay.
- **Milestone 5–6 (G9–G12):** Controlled AI Coding Assistant, Security hardening, CI/CD, and Benchmark validation.
