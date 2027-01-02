# SkillGap Radar AI — Adaptive Career Intelligence Platform

Production-oriented Android & FastAPI platform helping students and job seekers uncover missing career skills, discover jobs from authorised sources, follow prerequisite-ordered learning roadmaps, validate skills through assessments, and track progress toward their target role.

## Live Links

- **Web App**: https://skillgap-radar-api.onrender.com/
- **API Docs (Swagger)**: https://skillgap-radar-api.onrender.com/docs
- **Health Check**: https://skillgap-radar-api.onrender.com/health
- **Privacy Policy & Account Deletion**: https://skillgap-radar-api.onrender.com/privacy
- **Sitemap**: https://skillgap-radar-api.onrender.com/sitemap.xml

## Repository Structure

```text
├── android-app/          # Kotlin + Jetpack Compose + Material 3 + Hilt + Room + Retrofit
├── backend/              # FastAPI + SQLAlchemy 2.0 + Alembic + PyMuPDF + NetworkX + scikit-learn
│   ├── app/api/v1/       # Versioned REST API routers (45+ endpoints)
│   ├── app/core/         # Settings, DB, Argon2/JWT security, rate limiter, Premium/Admin guards
│   ├── app/models/       # 25+ UUID-keyed SQLAlchemy ORM models
│   ├── app/providers/    # Remotive, Arbeitnow, Adzuna, and YouTube Data API v3 adapters
│   ├── app/services/     # Pure business logic (resume NLP, DAG, gaps, matching, roadmap, simulator)
│   ├── migrations/       # Alembic migrations configuration
│   └── tests/            # End-to-end Pytest suite
├── database/seed_data/   # 48 skills (DAG), 10 career roles, 28 courses, demo jobs, assessments
├── docs/                 # ARCHITECTURE, API_SPECIFICATION, DATABASE_SCHEMA, DEPLOYMENT, PRIVACY_POLICY, USER_MANUAL, DEVELOPMENT_PROGRESS
├── docker-compose.yml    # PostgreSQL 16 + FastAPI (+ optional Redis profile)
└── .env.example          # Environment variable template (no real secrets)
```

## Quick Start (Backend — Zero Infrastructure)

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- OpenAPI / Swagger UI: `http://localhost:8000/docs`
- Health & provider status: `http://localhost:8000/health`
- Uses SQLite fallback automatically if PostgreSQL is not running; switch to PostgreSQL via `DATABASE_URL` or `docker compose up --build`.

### Run Tests

```powershell
python -m pytest -p no:cacheprovider backend/tests -v
```

### Accounts & Authentication

- Production runs with `SEED_DEV_ACCOUNTS=false` (no default demo accounts).
- New users verify their email via **Firebase Authentication** (or configure `SMTP_*` / HTTPS email providers as fallback).
- An optional single owner/admin account is provisioned via environment variables (`OWNER_EMAIL`, `OWNER_NAME`, `OWNER_PASSWORD`).

## Android App

Open `android-app/` in Android Studio (JDK 17–21, Android SDK 35). Debug builds point to `http://10.0.2.2:8000/api/v1/` (emulator host loopback). Release signing is strictly environment-driven (`KEYSTORE_PATH`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`) — never commit signing keys.

## Responsible Data & Security Principles

- Zero hardcoded secrets; all credentials via environment variables.
- No unauthorised web scraping — only authorised APIs (**Remotive**, **Arbeitnow**, **Adzuna**, **YouTube Data API v3**) and curated catalogues.
- Simulated/demo job listings and unconfigured YouTube fallbacks are **explicitly flagged** (`is_simulated: true`).
- Free vs. Premium restrictions are enforced **server-side** (HTTP `403`) as well as in the Android UI.
- Sandbox subscriptions charge **zero real money** during development.
- Resume parsing requires explicit user consent and user confirmation before saving skills.
- Full GDPR-style export (`/api/v1/users/me/export`) and hard deletion (`/api/v1/users/me`).

## Documentation Index

- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [API_SPECIFICATION.md](docs/API_SPECIFICATION.md)
- [DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- [DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [DEVELOPMENT_PROGRESS.md](docs/DEVELOPMENT_PROGRESS.md)
- [PRIVACY_POLICY.md](docs/PRIVACY_POLICY.md)
- [USER_MANUAL.md](docs/USER_MANUAL.md)
