# MAITREYI API Specification (Sprint 1 Foundation)

Base prefix: `/api/v1`

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register candidate account + initialize `candidate_profiles`
- `POST /api/v1/auth/login` — Authenticate candidate and issue Supabase-compatible JWT
- `GET /api/v1/auth/me` — Return current authenticated user + candidate profile

## Candidates (`/api/v1/candidates`)
- `GET /api/v1/candidates/me` — Retrieve candidate profile, skills, preferences, and dashboard summary stats
- `PATCH /api/v1/candidates/me` — Update candidate profile, experience level, skills, and preferred language

## Questions (`/api/v1/questions`)
- `GET /api/v1/questions` — List verified questions (public metadata only; never exposes hidden tests or reference solutions)
- `GET /api/v1/questions/{question_slug_or_id}` — Fetch active question version, problem statement, constraints, starter templates, and **public** test cases only

## Interviews (`/api/v1/interviews`)
- `POST /api/v1/interviews` — Validate configuration parameters, select verified questions, and persist immutable interview configuration snapshot
- `GET /api/v1/interviews` — List candidate's own interviews
- `GET /api/v1/interviews/{interview_id}` — Fetch interview details, active question instances, and current status

## Coding Workspace & Submissions (`/api/v1/submissions`)
- `PUT /api/v1/submissions/draft` — Upsert auto-saved editor code draft per `(user, question, language, interview?)`
- `GET /api/v1/submissions/draft` — Retrieve latest saved draft so code survives browser refreshes
- `POST /api/v1/submissions` — Create an immutable versioned code submission and execute against public (`mode="run"`) or public + hidden (`mode="submit"`) test suites
- `GET /api/v1/submissions` — List candidate's versioned submissions for a question or interview
- `GET /api/v1/submissions/{submission_id}` — Retrieve submission source code and Metadata
- `GET /api/v1/submissions/{submission_id}/results` — Retrieve normalized execution results (hidden test inputs/outputs redacted if failed, summary counts preserved)

## Executions (`/api/v1/executions`)
- `GET /api/v1/executions/health` — Report active execution provider (`judge0` or `local_sandbox`) and supported languages
- `GET /api/v1/executions/{execution_id}` — Retrieve execution result record by ID
