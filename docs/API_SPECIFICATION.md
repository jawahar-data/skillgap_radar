# SkillGap Radar AI — API Specification (`/api/v1`)

Interactive OpenAPI / Swagger UI is served automatically by FastAPI at `/docs` (ReDoc at `/redoc`).

## Conventions

- Base URL: `http://localhost:8000/api/v1` (Android emulator: `http://10.0.2.2:8000/api/v1`)
- Authentication: `Authorization: Bearer <access_token>`
- Error format: `{ "detail": "...", "code": "..." }`
- Premium-locked endpoints return HTTP `403` with `{ "detail": "Premium subscription required...", "code": "PREMIUM_REQUIRED" }`

## Endpoints

### System
- `GET /health` — Health & DB connectivity status, configured external providers summary (no secrets)

### Authentication (`/auth`)
- `POST /api/v1/auth/register` — Register user (returns user + tokens + verification token in dev)
- `POST /api/v1/auth/login` — Login with email & password (Argon2/bcrypt)
- `POST /api/v1/auth/refresh` — Rotate access/refresh tokens
- `POST /api/v1/auth/logout` — Revoke current sessions (`token_version` increment)
- `POST /api/v1/auth/verify-email` — Verify email token
- `POST /api/v1/auth/forgot-password` — Request password reset token
- `POST /api/v1/auth/reset-password` — Complete password reset

### User Profile (`/users`)
- `GET /api/v1/users/me` — Full user, profile, subscription tier, skills summary
- `PATCH /api/v1/users/me` — Update profile, preferences, target role, notification settings
- `GET /api/v1/users/me/export` — Export personal data JSON (GDPR)
- `DELETE /api/v1/users/me` — Delete account & associated resume files

### Resumes (`/resumes`)
- `POST /api/v1/resumes/upload` — Upload PDF/DOCX (`consent=true` required), extract & normalise skills
- `GET /api/v1/resumes` — List user's resumes
- `GET /api/v1/resumes/{resume_id}` — Fetch parsed resume data
- `POST /api/v1/resumes/{resume_id}/confirm` — Save user-confirmed extracted skills to profile
- `DELETE /api/v1/resumes/{resume_id}` — Delete resume file & record

### Careers (`/careers`)
- `GET /api/v1/careers` — List active career roles
- `GET /api/v1/careers/{career_id}` — Role details
- `GET /api/v1/careers/{career_id}/skills` — Required & optional skills with importance weights

### Skills & Skill Gap Analysis (`/skills`)
- `GET /api/v1/skills` — Search/list taxonomy skills with aliases & prerequisites
- `GET /api/v1/skills/my` — User's current skills (manual, resume, assessment-verified)
- `POST /api/v1/skills/my` — Add/update/bulk-confirm user skills
- `DELETE /api/v1/skills/my/{skill_id}` — Remove skill from user profile
- `POST /api/v1/skills/analyse` — Run skill-gap analysis against target role & live job market
- `GET /api/v1/skills/gaps` — Latest categorised gaps (existing, improve, missing, optional) + explainability
- `GET /api/v1/skills/recommendations` — Priority-ranked skill recommendations with prerequisite graph ordering
- `GET /api/v1/skills/graph` — Prerequisite DAG nodes & edges (validated acyclic via NetworkX)

### Jobs & Matching (`/jobs`)
- `GET /api/v1/jobs` — Search & filter jobs (role, type, work mode, location, experience, recent, min match)
- `GET /api/v1/jobs/recommended` — Recommended jobs ranked by match score (detailed breakdown gated for Premium)
- `GET /api/v1/jobs/{job_id}` — Job details with source attribution & original application URL
- `GET /api/v1/jobs/{job_id}/match` — Detailed job-match breakdown (**Premium**)
- `POST /api/v1/jobs/sync` — Trigger authorised provider sync (Remotive, Arbeitnow, Adzuna) — Admin only

### Learning Resources (`/resources`)
- `GET /api/v1/resources` — Filter & rank learning resources (**Premium** for personalised ranking)
- `GET /api/v1/resources/courses` — Filtered course catalogue with ranking formula (**Premium**)
- `GET /api/v1/resources/youtube` — YouTube Data API recommendations / labelled curated fallback (**Premium**)
- `GET /api/v1/resources/{resource_id}` — Resource detail with external link attribution

### Learning Roadmap (`/roadmap`) (**Premium**)
- `POST /api/v1/roadmap/generate` — Dynamically build prerequisite-ordered roadmap & weekly schedule
- `GET /api/v1/roadmap` — Active roadmap with phases, tasks, progress %
- `GET /api/v1/roadmap/tasks` — Filterable tasks list
- `PATCH /api/v1/roadmap/tasks/{task_id}` — Update task status/hours & trigger adaptive recalculation

### Assessments (`/assessments`) (**Premium**)
- `GET /api/v1/assessments` — Available skill assessments
- `GET /api/v1/assessments/{assessment_id}` — Questions (answers stripped!)
- `POST /api/v1/assessments/{assessment_id}/submit` — Score attempt, update verified proficiency on pass, recommend revision on fail
- `GET /api/v1/assessments/history` — Attempt history

### What-If Career Simulator (`/simulator`) (**Premium**)
- `POST /api/v1/simulator/skills` — Simulate adding hypothetical skills -> projected match %, extra matching jobs, remaining gaps, hours & estimated cost (clearly labelled as model estimate)

### Subscriptions (`/subscriptions`)
- `GET /api/v1/subscriptions/plans` — Public plan catalogue (Free, Monthly, Annual)
- `GET /api/v1/subscriptions/status` — Current user entitlement, expiry, grace period
- `POST /api/v1/subscriptions/verify` — Verify sandbox test token or Google Play purchase token server-side
- `POST /api/v1/subscriptions/restore` — Restore eligible active subscription
- `POST /api/v1/subscriptions/webhook` — Server-to-server billing webhook (secret-validated)

### Notifications (`/notifications`)
- `GET /api/v1/notifications` — List user notifications
- `PATCH /api/v1/notifications/{notification_id}/read` — Mark read
- `GET /api/v1/notifications/preferences` — Get category toggles
- `PATCH /api/v1/notifications/preferences` — Update category toggles

### Administration (`/admin`) (**Admin Role Required**)
- `GET /api/v1/admin/analytics` — Platform KPIs
- `GET /api/v1/admin/users` — User management list
- `POST /api/v1/admin/careers` — Create new career role (no Android release needed!)
- `POST /api/v1/admin/skills` — Add skill + validate DAG for cycles
- `POST /api/v1/admin/skills/dependencies` — Add prerequisite edge (cycle-checked via NetworkX)
- `POST /api/v1/admin/jobs/import` — Import authorised job listings
- `POST /api/v1/admin/resources` — Add/manage curated resource
- `PATCH /api/v1/admin/resources/{resource_id}/toggle` — Enable/disable resource
- `POST /api/v1/admin/assessments/questions` — Add question to bank
- `GET /api/v1/admin/sync-logs` — Inspect API sync health & failures
- `PATCH /api/v1/admin/plans/{plan_code}` — Update configurable plan pricing/features
