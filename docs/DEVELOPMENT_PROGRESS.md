# SkillGap Radar AI — Development Progress Log

## Environment Audit (2026-12-31)
- Workspace initialised cleanly with `android-app/`, `backend/`, `database/seed_data/`, and `docs/`
- OS: Windows
- Python: 3.14.3 (default) — installed missing packages: `fastapi 0.170.8`, `alembic 1.20.1`, `PyJWT 2.15.1`, `email-validator 2.4.0`, `python-docx 1.2.0`, `PyMuPDF 2.3` (`scikit-learn 1.9.1`, `networkx 3.6.1`, `pandas 2.3.3`, `numpy 2.5.3`, `SQLAlchemy 2.0.50`, `argon2-cffi`, `bcrypt`, `uvicorn`, `pytest` present)
- Java/Android: JDK 25 & 27 installed, Android SDK `platforms/android-37.0`, `build-tools/36.0.0`, Gradle 9.6.0 cache present (no JDK 17/21 or SDK `android-35` installed yet; Android source & Gradle build scripts authored, APK compilation deferred until Android Studio / SDK 35 + JDK 17–21 are configured)
- Docker: Docker Desktop installed (daemon stopped during audit); `docker-compose.yml` provided for PostgreSQL 16 + optional Redis; zero-infra SQLite fallback verified locally
- External credentials: None configured yet; all integrations strictly read environment variables from `.env.example`

## Phase Checklist

| Phase | Scope | Status | Verification |
|---|---|---|---|
| Phase 1 | Foundation, docs, Docker, SQLAlchemy models, Alembic, FastAPI shell | Complete | Verified via `/health` & `/openapi.json` |
| Phase 2 | Auth (Argon2 + JWT + refresh/logout/verify/reset), profile, career & manual skills | Complete | Verified in `test_api_e2e.py` |
| Phase 3 | Resume upload (PDF/DOCX, consent check, alias normalisation, confirmation) | Complete | Verified in `test_api_e2e.py` |
| Phase 4 | Job providers (Remotive, Arbeitnow, Adzuna, labelled demo), deduplication, matching | Complete | Dedupe, filters, `is_simulated`, & match formula verified |
| Phase 5 | Skill taxonomy (48 skills, 10 roles), NetworkX DAG cycle check, gap scoring | Complete | Acyclicity & cycle rejection verified |
| Phase 6 | Curated courses (28 resources), YouTube Data API adapter + honest fallback, ranking | Complete | Free filter & honest fallback verified |
| Phase 7 | Dynamic topological learning roadmap, weekly schedule, progress updates | Complete | Generation & task completion verified |
| Phase 8 | Assessments bank (5 skills), stripped answers, verified badges, revision feedback | Complete | Fail vs. pass verification verified |
| Phase 9 | Subscriptions (Free/₹149/₹999), server-side gating (403), sandbox & webhook | Complete | All gated routes & sandbox flow verified |
| Phase 10 | Android Jetpack Compose app (Material 3 Dark/Light, Hilt, Room, DataStore, Retrofit, WorkManager) | Source Complete | Needs Android Studio / JDK 17–21 & SDK 35 to assembleDebug / bundleRelease |

## Test Results (`python -m pytest -p no:cacheprovider backend/tests -v`)
- `test_health_and_seed_catalogues`: **PASSED**
- `test_auth_failure_and_admin_rbac`: **PASSED**
- `test_full_end_to_end_career_intelligence_journey`: **PASSED**
- `test_admin_analytics_and_dag_cycle_prevention`: **PASSED**
- `test_refresh_logout_and_password_reset`: **PASSED**
- Result: **5 passed, 0 failed** (1 non-fatal Starlette `httpx` deprecation warning)

## Bugs Found & Fixed During Testing
1. Duplicate `skill_aliases.alias_normalized` during seed (`"Python"` vs `"python"`, and duplicate `"gke"` alias across `kubernetes`/`gcp`) — fixed with global `seen_alias_norms` set in `seed_service.py` and unique alias in `skills.json`.
2. `email-validator` rejected `.local` reserved TLD in dev demo emails — updated default dev emails to `@skillgapradar.dev` in `config.py`, `.env.example`, and tests.
3. Replaced deprecated `import fitz` with `import pymupdf` to eliminate PyMuPDF FutureWarning.
