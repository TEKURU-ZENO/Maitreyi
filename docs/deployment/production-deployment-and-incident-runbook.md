# Production Deployment & Incident Recovery Runbook

## 1. Pre-Deployment Checklist
1. Set production secrets (`DATABASE_URL`, `JWT_SECRET_KEY` >= 32 bytes, `JUDGE0_API_URL`, `JUDGE0_API_KEY`, optional `OPENAI_API_KEY`).
2. Ensure `ENVIRONMENT=production` and `AUTO_CREATE_SCHEMA_IN_DEV=false` so Alembic migrations remain strictly authoritative.
3. Run database migration upgrade and question verification:
   ```bash
   alembic upgrade head
   python -m app.scripts.seed_questions
   ```
4. Build and launch production containers:
   ```bash
   docker compose -f infrastructure/docker/docker-compose.prod.yml up -d --build
   ```

## 2. Health & Observability Endpoints
- Liveness: `GET /health`
- Deep Readiness (DB + Judge0 Sandbox): `GET /api/v1/observability/health`
- Prometheus Scrape Target: `GET /metrics`
- Authenticated Aggregate Telemetry (LLM tokens, cost, completion rate): `GET /api/v1/observability/metrics`

## 3. Rollback & Incident Recovery
- **Application Rollback:** Redeploy previous container tag; if schema rollback is required, execute `alembic downgrade -1` after taking a PostgreSQL snapshot (`pg_dump -Fc`).
- **Interrupted Active Interviews:** Candidates automatically recover full session state, server-authoritative timers, drafts, and hash-verified event history via `GET /api/v1/interviews/{id}/recover` and WebSocket `after_sequence` catch-up.
- **Judge0 Sandbox Degradation:** Monitor `judge0_reachable` on `/api/v1/observability/health` and restart `judge0-workers` if queue latency spikes.
