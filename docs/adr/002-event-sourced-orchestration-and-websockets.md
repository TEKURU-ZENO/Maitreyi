# ADR 002: Event-Sourced Interview Orchestration & Authenticated WebSockets

## Status
Accepted (Phase 02)

## Context
MAITREYI interviews must survive browser refreshes, network interruptions, and backend restarts without losing active state, timer integrity, or submission ordering.

## Decisions
1. **13-State Deterministic State Machine (`state_machine.py`):**
   - Server-authoritative state transitions (`CREATED`, `INITIALIZING`, `QUESTION_INITIALIZING`, `INTERVIEW_ACTIVE`, `CODING`, `DISCUSSION`, `QUESTION_COMPLETED`, `EVALUATING`, `COMPLETED`, `PAUSED`, `EXPIRED`, `CANCELLED`, `FAILED`).
   - The LLM recommends actions (`InterviewerDecisionOutput.recommended_action`), while `OrchestrationEngine` deterministically validates and executes transitions.
2. **SHA-256 Hash-Chained Event Store (`event_store.py`):**
   - Every event in `interview_events` carries a contiguous `sequence`, optional `idempotency_key`, `prev_hash`, and `event_hash` so historical sessions can be cryptographically audited and reconstructed for replay.
3. **Authenticated Room WebSockets (`/ws/interviews/{interview_id}`):**
   - Validates Bearer/query JWT on handshake, enforces candidate/recruiter resource ownership, replays missed events via `after_sequence`, supports `ping`/`pong` heartbeats, and rejects untrusted client attempts to publish server events.
