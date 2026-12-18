# ADR 001: Modular Monolith, Supabase-Compatible Auth, and Dual Execution Adapter

## Status
Accepted (Sprint 1)

## Context
MAITREYI requires clean domain separation between candidate identity, question management, code execution, interview orchestration, AI interviewing, and rubric evaluation, while enabling rapid local iteration and deterministic automated testing.

## Decisions

### 1. Modular Monolith Backend (`apps/api`)
- All domain modules (`auth`, `candidates`, `questions`, `interviews`, `orchestration`, `interviewer`, `submissions`, `execution`, `evaluation`, `transcripts`, `reports`) live inside one FastAPI deployment with strict module boundaries (`schemas.py`, `models.py`, `repository.py`, `service.py`, `router.py`).
- Cross-module communication uses explicit service/interface contracts rather than ad-hoc shared state.

### 2. Supabase-Compatible JWT Authentication
- Production and hosted environments can validate Supabase Auth JWTs (`SUPABASE_JWT_SECRET` / JWKS) directly.
- Local Docker development includes built-in Supabase-compatible JWT issuance (`/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/me`) using the exact same `sub` (UUID), `email`, and role claims structure so switching between local PostgreSQL auth and hosted Supabase Auth requires zero changes to protected route dependencies or candidate tables.

### 3. Execution Provider Adapter (`Judge0` + `LocalSandbox` fallback)
- `ExecutionProvider` defines a clean async interface used by `ExecutionService`.
- **Primary provider (`judge0`):** Submits code to self-hosted Judge0 CE (via `infrastructure/docker/docker-compose.yml`) or a remote Judge0 endpoint with CPU, memory, and wall-time limits.
- **Fallback/Dev provider (`local_sandbox` / `auto`):** When Judge0 is warming up or unavailable in CI/unit tests, `auto` mode can execute Python/JavaScript test harnesses in a restricted, resource-timed isolated temporary directory with stripped environment variables so hidden secrets are never exposed and Sprint 1 automated tests run deterministically anywhere.
