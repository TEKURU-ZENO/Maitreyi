# Sprint 1 Acceptance Specification & Build Gates

## Exit Criterion
> A logged-in candidate can open one DSA problem, write a Python solution, submit it, execute test cases, and retrieve the results.

## Checklist
1. **Monorepo initialized:** `apps/web`, `apps/api`, `packages/*`, `infrastructure/docker`, `datasets/*`, `docs/*`, `.github/workflows`.
2. **Authentication & Authorization (G1 foundation):**
   - Candidate can register, log in, view/edit profile, and access only their own drafts, interviews, and submissions.
3. **Question Bank & Seeded Verified Question (G2 foundation):**
   - Verified DSA problems (`DSA-001: Two Sum`, `DSA-002: Valid Parentheses`, `DSA-003: Maximum Subarray`) stored in `datasets/questions/` with validated reference solutions, public & hidden test suites, starter templates, complexity targets, and rubric dimensions.
   - Hidden test cases and reference solutions are strictly server-only and never serialized in candidate API responses.
4. **Monaco Workspace & Persistence (G3 foundation):**
   - Monaco Editor supports Python, JavaScript, Java, and C++ starter templates, auto-save drafts across refreshes, and immutable submission version history.
5. **Code Execution & Judge0 Adapter (G4 foundation):**
   - Submissions are validated, executed via `Judge0ExecutionProvider` (or isolated `LocalSandboxExecutionProvider` in `auto`/offline mode), timed, normalized, and linked deterministically to the immutable submission version.
6. **Automated Verification:**
   - Pytest suite verifies auth isolation, hidden-test confidentiality, draft persistence, passing/failing/syntax-error/timeout code submissions, and interview snapshot creation.
   - Next.js TypeScript compilation & production build pass cleanly.
