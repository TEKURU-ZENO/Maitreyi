# MAITREYI — AI Technical Interview Intelligence Platform

> **Beyond answering. Demonstrating intelligence.**  
> Adaptive technical assessment platform engineered around three independent forms of intelligence: **Execution Intelligence**, **Interview Intelligence**, and **Evaluation Intelligence**.

---

## Repository Structure

```text
MAITREYI/
├── apps/
│   ├── web/                    # Next.js App Router + TypeScript + Tailwind + Monaco Editor
│   └── api/                    # FastAPI modular monolith + SQLAlchemy 2.0 + Alembic + Judge0 adapter
├── packages/
│   ├── shared-types/           # Shared TypeScript API contracts & enums
│   └── shared-ui/              # Shared design tokens & UI metadata
├── infrastructure/
│   ├── docker/                 # Local PostgreSQL, Redis, and Judge0 CE Docker Compose stack
│   ├── monitoring/             # Observability configuration stubs
│   └── deployment/             # Deployment specs
├── datasets/
│   ├── questions/              # Verified DSA question repository (JSON definitions)
│   ├── reference-solutions/    # Verified reference implementations per problem
│   └── evaluation-benchmarks/  # Golden evaluation benchmark schemas
├── docs/
│   ├── architecture/           # Complete Engineering & Development Blueprint
│   ├── adr/                    # Architecture Decision Records
│   ├── api/                    # REST & WebSocket API specifications
│   └── testing/                # Sprint & Gate acceptance criteria
└── .github/workflows/          # Automated CI pipelines
```

---

## Quick Start (Sprint 1 Local Development)

### 1. Start Infrastructure (Docker Compose)
To start PostgreSQL, Redis, and Judge0 CE locally:
```powershell
docker compose -f infrastructure/docker/docker-compose.yml up -d postgres redis
# Optional full Judge0 sandbox (requires WSL2 / privileged containers):
docker compose -f infrastructure/docker/docker-compose.yml up -d
```

> **Zero-Friction Dev Mode:** If Docker is not running, `apps/api` supports local SQLite (`DATABASE_URL=sqlite:///./maitreyi_dev.db`) for instant boot/testing while keeping full PostgreSQL + Alembic compatibility, and `EXECUTION_PROVIDER=auto` uses Judge0 when reachable at `JUDGE0_API_URL` and automatically falls back to the isolated local test runner when Judge0 is offline.

### 2. Run Backend (`apps/api`)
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

### 3. Run Frontend (`apps/web`)
```powershell
cd apps/web
Copy-Item .env.example .env.local
npm install
npm run dev
```
Open `http://localhost:3000` to register/sign in, browse the Candidate Dashboard, configure a session or open a verified DSA challenge, write solutions in Monaco Editor, run public/full test suites, and inspect versioned submission results.

### 4. Run Automated Tests
```powershell
cd apps/api
pytest -v
```
