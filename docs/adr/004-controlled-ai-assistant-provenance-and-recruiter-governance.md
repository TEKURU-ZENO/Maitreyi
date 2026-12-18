# ADR 004: Controlled AI Coding Assistant Provenance & Recruiter Governance

## Status
Accepted (Phases 09 & 10)

## Decisions
1. **Three Controlled Modes (`ASK`, `PLAN`, `AGENT`):**
   - Disabled by default in unassisted assessments (`allow_ai_assistant: false`).
   - In `AGENT` mode, proposed modifications generate a unified diff (`PENDING`) requiring explicit candidate `ACCEPT`, `REJECT`, or `ROLLBACK`.
   - Accepted edits create `CodeProvenanceRecord` entries so the Evaluation Engine transparently reports `assisted_ratio` and flags high assistance paired with weak verbal justification.
2. **Recruiter & Reviewer Governance:**
   - Human reviewer overrides (`POST /api/v1/evaluations/{id}/override`) immutably preserve `original_snapshot` alongside `override_reviewer_id`, `override_notes`, and `audit_logs`.
   - Optional voice/video features require explicit opt-in `MediaConsent` and prohibit facial/emotion behavioral inference.
