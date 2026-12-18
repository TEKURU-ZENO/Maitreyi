# Security, Privacy, Ethics & Data Retention Policy

## 1. Sandbox & Execution Isolation
- Untrusted candidate code is scanned pre-execution by `security_guard.py` (blocking network, FFI, raw process spawning, and filesystem mutations) and executed inside isolated Judge0 containers (`enable_network=false`, CPU/wall-time/memory/process caps) or stripped-environment ephemeral sandboxes.
- Hidden test inputs, expected outputs, and reference solutions are strictly server-only and redacted across all candidate APIs and LLM prompts.

## 2. Prompt-Injection & Assessment Integrity
- Candidate text and code comments are treated as untrusted data and scanned for override directives before LLM processing.
- Append-only `interview_events` and `transcripts` are protected by SHA-256 hash chains and tamper-blocking routes.

## 3. Ethical AI & Identity Blindness
- Qualitative rubric scoring strips candidate names and email identifiers to guarantee demographic/name invariance.
- MAITREYI explicitly prohibits facial-expression, emotion, or biometric behavioral inference in optional voice/video modes.

## 4. Candidate Privacy, Consent & Data Controls
- Shareable report links require explicit `candidate_consent=true`, carry time-bounded expiration, and can be revoked immediately (`DELETE /api/v1/reports/share/{token}`).
- Candidates can export their complete data bundle (`GET /api/v1/candidates/me/export`) or permanently delete their account and associated records (`DELETE /api/v1/candidates/me`).
