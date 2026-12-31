# SkillGap Radar AI — System Architecture

## Overview

SkillGap Radar AI is a modular, layered career intelligence platform consisting of:

1. **Android Mobile App** (`android-app/`): Kotlin + Jetpack Compose + Material 3 following MVVM, Repository pattern, Hilt DI, Retrofit/OkHttp, Room, DataStore, Navigation Compose, Coil, and WorkManager.
2. **Backend API** (`backend/`): Python FastAPI with strict separation between API routes, business services, repositories, SQLAlchemy ORM models, Pydantic schemas, and external provider adapters.
3. **Database** (`PostgreSQL 16` via Docker/production, with portable `SQLite` fallback for zero-infrastructure local development).
4. **External Integrations** (strictly backend-mediated, credentials via environment variables):
   - Authorised Job APIs: **Remotive**, **Arbeitnow**, **Adzuna** (when configured)
   - **YouTube Data API v3** (when `YOUTUBE_API_KEY` is configured)
   - Curated course catalogue (Coursera, Udemy, edX, NPTEL, SWAYAM, freeCodeCamp, Kaggle, Microsoft Learn, AWS Skill Builder, Google Cloud Skills Boost, Databricks, official docs)
   - **Google Play Billing** (production purchase verification; sandbox mode in development)
   - **Firebase Cloud Messaging** (optional push notifications; local WorkManager/notifications by default)

## Layered Architecture

```text
Android Application (Jetpack Compose / MVVM / Hilt)
        │  HTTPS / REST + Bearer JWT
        ▼
FastAPI Backend (/api/v1)
        ├── Middleware: CORS, Security Headers, Rate Limiter, Request Logging
        ├── API Routers (thin HTTP validation & response mapping)
        ├── Services Layer (pure business logic)
        │     ├── auth_service          (Argon2/bcrypt, JWT access/refresh, reset, sessions)
        │     ├── user_service          (profile, preferences, export, GDPR delete)
        │     ├── resume_service        (PDF/DOCX extraction, cleaning, section & skill NLP)
        │     ├── skill_engine          (taxonomy, alias normalisation, NetworkX DAG check)
        │     ├── gap_analysis_service  (weighted priority scoring & explanations)
        │     ├── job_service           (normalisation, dedupe, role classification)
        │     ├── matching_service      (weighted job match & TF-IDF semantic similarity)
        │     ├── resource_service      (course catalogue + YouTube ranking & filtering)
        │     ├── roadmap_service       (topological DAG roadmap + weekly schedule)
        │     ├── assessment_service    (validated question bank, scoring, adaptive feedback)
        │     ├── simulator_service     (what-if skill match estimator)
        │     ├── subscription_service  (tier gating, sandbox & Play Billing verification)
        │     ├── notification_service  (category-filtered notifications & reminders)
        │     └── admin_service         (RBAC-protected catalogue & sync management)
        ├── Providers Layer (external HTTP adapters)
        │     ├── job_providers/ (remotive.py, arbeitnow.py, adzuna.py, base.py)
        │     └── youtube_provider.py
        ├── Repositories / SQLAlchemy 2.0 ORM
        ▼
PostgreSQL (production) / SQLite (zero-infra dev & pytest)
```

## Security & Privacy Boundaries

- The Android app **never** talks directly to PostgreSQL or third-party APIs requiring secrets.
- All secrets come from environment variables (`pydantic-settings`).
- Passwords hashed using Argon2 (via `argon2-cffi`) with bcrypt verification compatibility.
- Short-lived JWT access tokens + rotating refresh tokens persisted/revoked via `refresh_tokens` / token version tracking.
- Free vs. Premium access is enforced **both** on the backend (`require_premium` dependency returning HTTP 403 with upgrade metadata) and reflected in the Android UI with lock indicators.
- Admin endpoints require `role == "admin"` (HTTP 403 otherwise).
- Simulated/demo data (jobs, YouTube fallback, sandbox subscriptions) is **always** flagged with `is_simulated: true` and labelled clearly in UI responses.
- Resume files are stored per-user with strict MIME/extension/size validation, consent flag check, and hard delete support.

## Android Module Structure

Inside `android-app/`, clean package/module separation maps to the specification:
- `app/` — Application entry, Hilt DI wiring, Navigation Compose graph, bottom navigation shell
- `core/` — Design system (Material 3 Dark/Light), networking (Retrofit/OkHttp/TokenAuthenticator), DataStore secure preferences, Room DB cache, common UI states (skeleton, empty, error, offline banner)
- `data/` — API DTOs, Room entities/DAOs, Repository implementations
- `domain/` — Domain models & repository interfaces
- `feature-auth/` — Splash, Onboarding, Login, Register, Forgot Password, Email Verification
- `feature-skills/` — Profile Setup, Resume Upload, Skill Selection, Career Goal, Skill Gap Analysis, Skills to Improve, Home Dashboard
- `feature-jobs/` — Job Discovery, Filters, Job Details, Job Match Analysis
- `feature-learning/` — Course Recommendations, YouTube Recommendations, Learning Roadmap, Task Details, Assessments & Results, Progress, What-If Simulator
- `feature-subscription/` — Paywall, Subscription Plans, Status, Restore Purchases, Settings, Privacy/Terms, Account Deletion
