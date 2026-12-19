# MAITREYI Production Deployment, Security Boundaries & Operations Runbook

## 1. Untrusted Code Execution Boundaries

MAITREYI enforces two distinct untrusted execution paths—neither is permitted to execute directly on the production API host process:

1. **Single-Problem Algorithmic Execution (`apps/api/app/modules/execution/`):**
   - Pre-execution AST & pattern scanner (`security_guard.py`) rejects network, subprocess, FFI, and filesystem calls.
   - Hardened Judge0 topology (`infrastructure/docker/docker-compose.yml`) runs with `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 128`, memory/CPU caps, `noexec` `/tmp`, and an `internal: true` network (`judge0_isolated_net`) with zero internet egress.
2. **Multi-File Repository Test Execution (`apps/api/app/modules/repo_workspace/sandbox_runner.py`):**
   - Candidate edits under `tests/` are blocked (`403 Forbidden`) and canonical server-trusted `tests/*` are injected into a fresh external staging directory on every run.
   - Executes inside a disposable container:
     ```bash
     docker run --rm --network=none --cpus=0.50 --memory=256m --memory-swap=256m \
       --pids-limit=64 --read-only --cap-drop=ALL --security-opt=no-new-privileges:true \
       --tmpfs /tmp:rw,noexec,nosuid,size=32m --user 65534:65534 ...
     ```
   - In `ENVIRONMENT=production` or `staging`, if no container runtime is available, `sandbox_runner.py` **hard-fails with `503 Service Unavailable`** rather than falling back to host `subprocess` execution.
   - For public multi-tenant SaaS, pair disposable containers with `gVisor (runsc)` or ephemeral Firecracker microVMs.

---

## 2. Founder Demo Gating & Multi-Tenant Isolation

- In `ENVIRONMENT=production` or `staging`, `/api/v1/demo/bootstrap` and `/api/v1/demo/reset` are **disabled by default (`403 Forbidden`)** unless `ALLOW_FOUNDER_DEMO_IN_PRODUCTION=true` is explicitly configured.
- `/api/v1/demo/reset` is rate-limited and requires either an active `scope=demo_sandbox` Bearer token or `X-Founder-Demo-Key` matching `FOUNDER_DEMO_RESET_SECRET`.
- Demo tokens carry `scope="demo_sandbox"` and `role="candidate"`, and are blocked (`403 Forbidden`) from creating organizations, accepting real assessment invitations, or accessing any non-demo interview or report.

---

## 3. Database Migrations, Backups & Disaster Recovery

### Upgrade & Rollback Procedure (PostgreSQL 16 / Supabase)
```bash
cd apps/api
alembic upgrade head
# Emergency single-step rollback:
alembic downgrade -1
```

### Automated Backup & Restoration Drill
Run the built-in backup and foreign-key restoration verification drill prior to every release:
```bash
cd apps/api
python -m app.scripts.backup_and_restore_drill
python -m app.scripts.security_and_container_audit
```

---

## 4. Multi-Provider AI Failover & Incident Response

- Inspect live provider health, active failover chain (`Cloud -> Ollama -> LM Studio -> Heuristic`), and circuit-breaker states (`CLOSED` / `OPEN` / `HALF_OPEN`) at:
  - `GET /api/v1/observability/llm-status?refresh=true`
  - `GET /api/v1/observability/metrics` (tracks `llm_provider_failures_total`, `llm_malformed_outputs_total`, and `llm_circuit_opened_<provider>_total`).
- Every interviewer turn, JD plan, repository patch, and evaluation embeds `ai_attribution` disclosing the exact generating provider, model, tier, prompt version, and whether failover or heuristic fallback occurred.
