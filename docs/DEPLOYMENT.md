# SkillGap Radar AI — Deployment & Google Play Store Guide

This project is deployed in two stages:
1. **Stage A (Now):** Deploy the FastAPI backend + web app + PostgreSQL to a live HTTPS URL.
2. **Stage B (Later):** Point the Android app to that HTTPS URL, build a signed `.aab`, and publish to Google Play Store.

---

## Stage A — Deploy Live HTTPS Backend + Web App (Render Blueprint)

### 1. Push Code to GitHub
The included `.gitignore` already excludes `.env`, `*.db`, `uploads/`, keystores, and service account JSON files.
```powershell
git init
git add .
git commit -m "Initial SkillGap Radar AI release"
# Create an empty repository on GitHub, then:
git remote add origin https://github.com/<your-username>/<your-repo>.git
git branch -M main
git push -u origin main
```

### 2. Deploy on Render (Free Tier Supported)
1. Go to [Render](https://render.com) → **New** → **Blueprint**.
2. Connect your GitHub repo. Render automatically detects [`render.yaml`](../render.yaml).
3. Set your **SMTP** environment variables so users receive real 6-digit OTP emails in production:
   - `SMTP_HOST` (e.g. `smtp.gmail.com` or Brevo/Resend SMTP host)
   - `SMTP_PORT` (`587`)
   - `SMTP_USER`
   - `SMTP_PASSWORD` (use an **App Password**, never your normal email password)
   - `SMTP_FROM_EMAIL`
   > **Important:** In `APP_ENV=production`, `dev_otp` is hidden for security. Without SMTP configured, users cannot receive OTP codes to sign in.
4. Click **Apply**. Render builds `backend/Dockerfile` (which bundles `database/seed_data/`), creates PostgreSQL 16, generates `JWT_SECRET_KEY`, and gives you a live HTTPS URL like `https://skillgap-radar-api.onrender.com`.
5. After deploy, update `CORS_ORIGINS` if your final domain differs from `render.yaml`.
6. Verify:
   - `https://<your-domain>/health` → `"status": "ok"`, `"database_connected": true`
   - `https://<your-domain>/` → loads the responsive web & mobile app directly
   - `https://<your-domain>/docs` → Swagger API docs

*(Alternative hosts: Railway, Fly.io, or Google Cloud Run also work with `backend/Dockerfile` using repo root `.` as the Docker build context — `PORT` is read automatically from the environment, and `postgres://` / `postgresql://` URLs are normalized to `postgresql+psycopg2://`.)*

---

## Stage B — Publish Android App to Google Play Store (Later)

### 1. Prerequisites
- Install **Android Studio** (includes JDK 17–21 and Android SDK 35 — required to compile `android-app/`).
- Create a **Google Play Console** developer account (\$25 one-time fee).

### 2. Point the Android App to Your Live HTTPS Backend
Edit `android-app/app/build.gradle.kts` under `buildTypes.release`:
```kotlin
buildConfigField("String", "API_BASE_URL", "\"https://<your-domain>/api/v1/\"")
```
Ensure `usesCleartextTraffic` remains disabled in release builds (HTTPS only).

### 3. Generate a Release Keystore (Keep Secret — Never Commit!)
```powershell
keytool -genkey -v -keystore skillgap-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias skillgap
```
Set environment variables before building:
```powershell
$env:KEYSTORE_PATH = "C:\secure\path\skillgap-release.jks"
$env:KEYSTORE_PASSWORD = "<strong-password>"
$env:KEY_ALIAS = "skillgap"
$env:KEY_PASSWORD = "<strong-password>"
```

### 4. Build Debug APK (for phone testing) & Release AAB (for Play Store)
```powershell
cd android-app
.\gradlew.bat assembleDebug    # outputs app\build\outputs\apk\debug\app-debug.apk
.\gradlew.bat bundleRelease    # outputs app\build\outputs\bundle\release\app-release.aab
```

### 5. Production Billing & Store Compliance Checklist
Before opening the app publicly on Google Play:
- [ ] Switch backend `BILLING_ENV=google_play`, set `GOOGLE_PLAY_PACKAGE_NAME=com.skillgapradar.ai`, and upload `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` (never commit it).
- [ ] Configure Google Play Billing products matching `premium_monthly` and `premium_annual`.
- [ ] Host your **Privacy Policy** (`docs/PRIVACY_POLICY.md`) and **Terms of Service** on public HTTPS URLs and link them in Play Console.
- [ ] Include an account/data deletion URL (the app already has `DELETE /api/v1/users/me` and a Delete Account button inside Profile).
- [ ] Configure **Firebase Cloud Messaging** (`FCM_CREDENTIALS_PATH`) if you want push notifications.
- [ ] Upload `app-release.aab` to Play Console **Internal Testing** first, then **Closed Testing** (Google requires 12–20 testers for 14 days on new personal accounts), then **Production**.
- [ ] Add custom app launcher icons (`mipmap-*`) replacing the default Android icon in `AndroidManifest.xml`.

---

## Local Development Reference

### Docker Compose (PostgreSQL 16 + FastAPI)
```powershell
docker compose up --build
```
Optional Redis cache profile:
```powershell
docker compose --profile with-redis up --build
```

### Local Backend Without Docker (SQLite Fallback)
```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### External Services & Environment Variables
| Service | Env Var(s) | Required? | Behaviour When Unset |
|---|---|---|---|
| PostgreSQL | `DATABASE_URL` | Production | Falls back to local SQLite |
| SMTP Email (OTP) | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Production | Shows `dev_otp` in non-prod only |
| Remotive / Arbeitnow | `ENABLE_REMOTIVE_SYNC`, `ENABLE_ARBEITNOW_SYNC` | Optional | Enabled by default |
| Adzuna API | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Optional | Sync skipped gracefully |
| YouTube Data API v3 | `YOUTUBE_API_KEY` | Optional | Returns labelled search fallback links |
| Google Play Billing | `BILLING_ENV=google_play`, `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` | Play Store prod | Sandbox mode (₹0 charged) |
| Firebase Cloud Messaging | `FCM_CREDENTIALS_PATH` | Optional | In-app notifications only |
| Google Sign-In | `GOOGLE_OAUTH_CLIENT_ID` | Optional | Email OTP + password login active |
