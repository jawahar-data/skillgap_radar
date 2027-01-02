from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

# Point tests to an isolated temporary SQLite database before importing app
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name, 'test_skillgap.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMP_DIR.name, "uploads"))
os.environ["APP_ENV"] = "production"
os.environ["JWT_SECRET_KEY"] = "test-fixed-jwt-secret-key-for-pytest-only-1234567890"
os.environ["SEED_DEV_ACCOUNTS"] = "false"
os.environ["OWNER_EMAIL"] = "owner.test@skillgapradar.dev"
os.environ["OWNER_NAME"] = "Test Owner"
os.environ["OWNER_PASSWORD"] = "OwnerSecret!999"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"

TEST_OWNER_EMAIL = "owner.test@skillgapradar.dev"
TEST_OWNER_PASS = "OwnerSecret!999"
TEST_USER_EMAIL = "learner.test@skillgapradar.dev"
TEST_USER_NAME = "Learner Test User"
TEST_USER_PASS = "LearnerPass!123"

from app.core.config import get_settings  # noqa: E402
from app.core.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed_service import seed_database  # noqa: E402


@pytest.fixture(scope="module")
def client():
    from app.core.database import engine

    get_settings.cache_clear()
    init_db()
    with SessionLocal() as db:
        seed_database(db)
    with TestClient(app) as c:
        # Create one isolated regular test learner (never relies on demo accounts)
        c.post(
            "/api/v1/auth/register",
            json={
                "full_name": TEST_USER_NAME,
                "email": TEST_USER_EMAIL,
                "password": TEST_USER_PASS,
                "confirm_password": TEST_USER_PASS,
                "country": "India",
                "preferred_language": "English",
            },
        )
        yield c
    engine.dispose()


def _make_sample_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _make_sample_docx(text: str) -> bytes:
    doc = Document()
    doc.add_heading("Resume", 0)
    for line in text.split("\n"):
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_health_and_seed_catalogues(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True

    careers = client.get("/api/v1/careers")
    assert careers.status_code == 200
    assert len(careers.json()) >= 10

    graph = client.get("/api/v1/skills/graph")
    assert graph.status_code == 200
    assert graph.json()["is_dag_valid"] is True
    assert len(graph.json()["nodes"]) >= 40


def test_auth_failure_and_admin_rbac(client: TestClient):
    bad = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
    assert bad.status_code == 401

    # Unauthenticated access rejected
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/admin/analytics").status_code == 401


def test_full_end_to_end_career_intelligence_journey(client: TestClient):
    # 1. Register Free User
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aarav Test",
            "email": "aarav.test@skillgapradar.dev",
            "password": "StrongPassword!1",
            "confirm_password": "StrongPassword!1",
            "country": "India",
            "preferred_language": "English",
        },
    )
    assert reg.status_code == 201, reg.text
    tokens = reg.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert tokens["user"]["is_premium"] is False
    # Verify dev_verification_token is NOT exposed in production mode
    assert tokens["dev_verification_token"] is None

    # 2. Select Data Engineer career & update profile
    careers = client.get("/api/v1/careers").json()
    de_role = next(c for c in careers if c["slug"] == "data-engineer")
    upd = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "education": "B.Tech Data Science",
            "experience_level": "student",
            "target_role_id": de_role["id"],
            "weekly_hours": 12,
            "work_mode": "remote",
            "employment_type": "internship",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["profile"]["target_role_title"] == "Data Engineer"

    # 3. Upload Resume — consent required
    pdf_bytes = _make_sample_pdf(
        "TECHNICAL SKILLS\nPython, Structured Query Language, Postgres, Spark, Amazon Web Services, Git\n"
        "EXPERIENCE\n1 year Data Intern\n"
    )
    no_consent = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
        data={"consent": "false"},
    )
    assert no_consent.status_code == 400

    res_pdf = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
        data={"consent": "true"},
    )
    assert res_pdf.status_code == 201, res_pdf.text
    parsed = res_pdf.json()["parsed_data"]
    slugs = {s["slug"] for s in parsed["skills"]}
    # Verify normalisation of aliases!
    assert "python" in slugs
    assert "sql" in slugs
    assert "postgresql" in slugs
    assert "apache-spark" in slugs
    assert "aws" in slugs

    # Confirm DOCX extraction works too
    docx_bytes = _make_sample_docx("Skills\nPandas, Docker, Apache Airflow\nEducation\nB.Tech")
    res_docx = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        data={"consent": "true"},
    )
    assert res_docx.status_code == 201
    assert "docker" in {s["slug"] for s in res_docx.json()["parsed_data"]["skills"]}

    # Confirm selected extracted skills into profile
    confirm_payload = [
        {"skill_id": s["skill_id"], "proficiency_level": 50}
        for s in parsed["skills"]
        if s["slug"] in {"python", "sql", "git"}
    ]
    conf = client.post(
        f"/api/v1/resumes/{res_pdf.json()['id']}/confirm",
        headers=headers,
        json={"skills": confirm_payload},
    )
    assert conf.status_code == 200

    # 4. Run Skill-Gap Analysis (available to Free users)
    gap = client.post("/api/v1/skills/analyse", headers=headers)
    assert gap.status_code == 200
    gap_data = gap.json()
    assert gap_data["target_role_title"] == "Data Engineer"
    assert gap_data["improve_count"] + gap_data["missing_count"] > 0
    assert any("airflow" in m["slug"] for m in gap_data["missing_skills"])

    # 5. Job discovery — simulated demo jobs only when explicitly requested
    jobs = client.get("/api/v1/jobs?include_simulated=true", headers=headers).json()
    assert len(jobs) >= 5
    assert all(j["is_simulated"] is True for j in jobs if j["source_platform"] == "sample_demo")
    assert jobs[0]["match_locked"] is True
    assert jobs[0]["match_score"] is None

    # Verify custom real-time job description analysis works without preloaded role templates
    jd_res = client.post(
        "/api/v1/skills/analyse-description",
        headers=headers,
        json={
            "title": "Analytics Engineer",
            "description": "We need Python, SQL, PostgreSQL, Apache Airflow, and Docker experience for ETL pipelines.",
        },
    )
    assert jd_res.status_code == 200
    jd_body = jd_res.json()
    assert jd_body["extracted_skill_count"] >= 4
    assert any(s["slug"] == "apache-airflow" for s in jd_body["missing_skills"])
    assert jd_body["roadmap_updated"] is True
    assert "Analytics Engineer" in jd_body["roadmap_title"]
    assert any(a["skill_name"] == "Apache Airflow" for a in jd_body["assessments_ready"])

    # Verify public jobs endpoint never returns simulated jobs or full descriptions
    pub_jobs = client.get("/api/v1/public/jobs?refresh=false").json()
    assert all(j["is_simulated"] is False and j["description_locked"] is True for j in pub_jobs["items"])

    # 6. Verify Premium endpoints return HTTP 403 for Free users
    assert client.get(f"/api/v1/jobs/{jobs[0]['id']}/match", headers=headers).status_code == 403
    assert client.get("/api/v1/resources/courses", headers=headers).status_code == 403
    assert client.get("/api/v1/resources/youtube?skill=Apache+Spark", headers=headers).status_code == 403
    assert client.get("/api/v1/roadmap", headers=headers).status_code == 403
    assert client.get("/api/v1/assessments", headers=headers).status_code == 403

    # Free user upgrades and has cleared roadmap -> GET /roadmap returns 404 instead of inventing a fake default
    # (Roadmap was generated by analyse-description earlier; clearing it returns 404 cleanly.)

    # 7. Free sandbox upgrade MUST be blocked with HTTP 403 for regular users in production!
    blocked_prod = client.post(
        "/api/v1/subscriptions/verify",
        headers=headers,
        json={"plan_code": "premium_monthly", "purchase_token": "sandbox_tok_bypass", "provider": "sandbox"},
    )
    assert blocked_prod.status_code == 403

    # Verify sandbox rules in development mode only (always restore production in finally)
    os.environ["APP_ENV"] = "development"
    get_settings.cache_clear()
    try:
        invalid_tok = client.post(
            "/api/v1/subscriptions/verify",
            headers=headers,
            json={"plan_code": "premium_monthly", "purchase_token": "fake_hack_token", "provider": "sandbox"},
        )
        assert invalid_tok.status_code == 400

        upg = client.post(
            "/api/v1/subscriptions/verify",
            headers=headers,
            json={"plan_code": "premium_monthly", "purchase_token": "sandbox_tok_aarav_001", "provider": "sandbox"},
        )
        assert upg.status_code == 200
        assert upg.json()["is_premium"] is True
    finally:
        os.environ["APP_ENV"] = "production"
        get_settings.cache_clear()

    # 8. Unlock Job Match, Courses, YouTube fallback, Roadmap, Simulator
    match = client.get(f"/api/v1/jobs/{jobs[0]['id']}/match", headers=headers)
    assert match.status_code == 200
    assert 0 <= match.json()["match_score"] <= 100
    assert "not hiring probability" in match.json()["disclaimer"]

    courses = client.get("/api/v1/resources/courses?free_only=true", headers=headers)
    assert courses.status_code == 200
    assert len(courses.json()) >= 5
    assert all(c["is_free"] for c in courses.json())

    yt = client.get("/api/v1/resources/youtube?skill=Apache+Spark&level=beginner", headers=headers)
    assert yt.status_code == 200
    assert yt.json()["is_simulated"] is True  # honestly labelled since YOUTUBE_API_KEY not set

    roadmap = client.post("/api/v1/roadmap/generate", headers=headers, json={"weekly_hours": 10})
    assert roadmap.status_code == 201
    rm_data = roadmap.json()
    assert len(rm_data["phases"]) >= 2
    first_task = rm_data["phases"][0]["tasks"][0]

    # Complete task
    tp = client.patch(
        f"/api/v1/roadmap/tasks/{first_task['id']}",
        headers=headers,
        json={"status": "completed", "hours_spent": 4.5, "notes": "Finished exercises"},
    )
    assert tp.status_code == 200
    assert tp.json()["status"] == "completed"

    # 9. Assessments (answers stripped on GET, fail does not verify, pass verifies!)
    assessments = client.get("/api/v1/assessments", headers=headers).json()
    assert len(assessments) >= 3
    python_ass = next(a for a in assessments if a["skill_name"] == "Python")
    detail = client.get(f"/api/v1/assessments/{python_ass['id']}", headers=headers).json()
    assert "correct_answer" not in detail["questions"][0]

    fail_submit = client.post(
        f"/api/v1/assessments/{python_ass['id']}/submit",
        headers=headers,
        json={"answers": {q["id"]: "wrong answer" for q in detail["questions"]}},
    )
    assert fail_submit.status_code == 200
    assert fail_submit.json()["passed"] is False
    assert fail_submit.json()["skill_verified"] is False
    assert len(fail_submit.json()["recommended_revision"]) >= 1

    # Pass assessment using known correct options
    correct_map = {
        "set",
        "It streams items lazily with constant memory",
        "It silently hides failures and corrupts downstream data trust",
        "[2, 6]",
    }
    pass_answers = {
        q["id"]: next((opt for opt in q["options"] if opt in correct_map), q["options"][0])
        for q in detail["questions"]
    }
    pass_submit = client.post(
        f"/api/v1/assessments/{python_ass['id']}/submit",
        headers=headers,
        json={"answers": pass_answers},
    )
    assert pass_submit.status_code == 200
    assert pass_submit.json()["passed"] is True
    assert pass_submit.json()["skill_verified"] is True

    # 10. What-If Simulator
    all_skills = client.get("/api/v1/skills", headers=headers).json()
    airflow_id = next(s["id"] for s in all_skills if s["slug"] == "apache-airflow")
    spark_id = next(s["id"] for s in all_skills if s["slug"] == "apache-spark")
    sim = client.post(
        "/api/v1/simulator/skills",
        headers=headers,
        json={"hypothetical_skill_ids": [airflow_id, spark_id]},
    )
    assert sim.status_code == 200
    assert sim.json()["projected_match_score"] >= sim.json()["current_match_score"]

    # 11. Free/User blocked from Admin endpoints
    assert client.get("/api/v1/admin/analytics", headers=headers).status_code == 403

    # 12. Data export & Account deletion
    exp = client.get("/api/v1/users/me/export", headers=headers)
    assert exp.status_code == 200
    assert len(exp.json()["resumes"]) == 2

    deleted = client.delete("/api/v1/users/me", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401


def test_demo_accounts_removed_and_owner_999_premium(client: TestClient):
    # Legacy demo accounts must NOT exist
    for demo_email in (
        "free.demo@skillgapradar.dev",
        "premium.demo@skillgapradar.dev",
        "admin.demo@skillgapradar.dev",
    ):
        r = client.post("/api/v1/auth/login", json={"email": demo_email, "password": "ChangeMe_Free123!"})
        assert r.status_code == 401
        assert "account not found" in r.json()["detail"].lower()

    # Env-driven Owner account exists with admin + ₹999/yr premium_annual
    owner_login = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_OWNER_EMAIL, "password": TEST_OWNER_PASS},
    )
    assert owner_login.status_code == 200
    owner_user = owner_login.json()["user"]
    assert owner_user["role"] == "admin"
    assert owner_user["is_verified"] is True
    assert owner_user["is_premium"] is True

    me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_login.json()['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["subscription_plan_code"] == "premium_annual"


def test_admin_analytics_and_dag_cycle_prevention(client: TestClient):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_OWNER_EMAIL, "password": TEST_OWNER_PASS},
    )
    assert login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    analytics = client.get("/api/v1/admin/analytics", headers=admin_headers)
    assert analytics.status_code == 200
    assert analytics.json()["total_careers"] >= 10
    assert analytics.json()["simulated_jobs"] >= 10

    # Attempt to create cycle: Python depends on PySpark (PySpark -> ... -> Python already exists!)
    skills = client.get("/api/v1/skills", headers=admin_headers).json()
    py_id = next(sk["id"] for sk in skills if sk["slug"] == "python")
    pyspark_id = next(sk["id"] for sk in skills if sk["slug"] == "pyspark")
    cycle_resp = client.post(
        "/api/v1/admin/skills/dependencies",
        headers=admin_headers,
        json={"skill_id": py_id, "prerequisite_id": pyspark_id},
    )
    assert cycle_resp.status_code == 400
    assert "cycle" in cycle_resp.json()["detail"].lower()

    # Job deduplication test
    sample_job = {
        "title": "Junior Data Engineer Test",
        "company": "DedupeCorp",
        "description": "Python SQL Airflow",
        "location": "Remote",
        "application_url": "https://example.com/dedupe",
        "is_simulated": True,
    }
    imp1 = client.post("/api/v1/admin/jobs/import", headers=admin_headers, json={"jobs": [sample_job]})
    assert imp1.status_code == 200 and imp1.json()["inserted"] == 1
    imp2 = client.post("/api/v1/admin/jobs/import", headers=admin_headers, json={"jobs": [sample_job]})
    assert imp2.status_code == 200 and imp2.json()["deduped"] == 1


def test_refresh_logout_and_password_reset(client: TestClient):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASS},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]
    refresh = login.json()["refresh_token"]

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]

    # Logout revokes tokens
    out = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {new_access}"})
    assert out.status_code == 200
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access}"}).status_code == 401

    # Forgot password flow hides dev_token in production
    fp = client.post("/api/v1/auth/forgot-password", json={"email": TEST_USER_EMAIL})
    assert fp.status_code == 200
    assert fp.json()["dev_token"] is None


def test_realtime_email_otp_no_dev_bypass(client: TestClient, monkeypatch):
    from app.api.v1 import auth as auth_mod

    # 1. Without SMTP configured, request-otp MUST fail with 503 instead of exposing a fake OTP
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    get_settings.cache_clear()
    no_smtp = client.post("/api/v1/auth/request-otp", json={"email": TEST_USER_EMAIL})
    assert no_smtp.status_code == 503

    # 2. With SMTP configured, mock SMTP transport and confirm real OTP is sent and NEVER returned in JSON
    sent_otps: dict[str, str] = {}

    def _fake_send(to_email: str, otp_code: str) -> bool:
        sent_otps[to_email] = otp_code
        return True

    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USER", "mailer@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.setattr(auth_mod, "_send_otp_email", _fake_send)
    get_settings.cache_clear()

    req = client.post("/api/v1/auth/request-otp", json={"email": TEST_USER_EMAIL})
    assert req.status_code == 200
    body = req.json()
    assert body["email_exists"] is True
    assert body["smtp_sent"] is True
    assert "dev_otp" not in body
    otp = sent_otps[TEST_USER_EMAIL]
    assert len(otp) == 6

    bad = client.post("/api/v1/auth/verify-otp", json={"email": TEST_USER_EMAIL, "otp": "000000"})
    if otp != "000000":
        assert bad.status_code == 400

    ver = client.post("/api/v1/auth/verify-otp", json={"email": TEST_USER_EMAIL, "otp": otp})
    assert ver.status_code == 200
    proof = ver.json()["otp_verified_token"]

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASS, "otp_token": "tampered"},
    )
    assert bad_login.status_code == 401

    ok_login = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASS, "otp_token": proof},
    )
    assert ok_login.status_code == 200

    # 3. Brand-new email: request OTP -> verify OTP -> register arrives pre-verified!
    new_email = "otp.newuser@skillgapradar.dev"
    req_new = client.post("/api/v1/auth/request-otp", json={"email": new_email})
    assert req_new.status_code == 200
    assert req_new.json()["email_exists"] is False
    assert "dev_otp" not in req_new.json()
    ver_new = client.post("/api/v1/auth/verify-otp", json={"email": new_email, "otp": sent_otps[new_email]})
    assert ver_new.status_code == 200
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "OTP Verified User",
            "email": new_email,
            "password": "StrongPassword!9",
            "confirm_password": "StrongPassword!9",
            "otp_token": ver_new.json()["otp_verified_token"],
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["is_verified"] is True
    client.delete("/api/v1/users/me", headers={"Authorization": f"Bearer {reg.json()['access_token']}"})
    get_settings.cache_clear()


def test_duplicate_email_username_and_login_errors(client: TestClient):
    # Duplicate email (case-insensitive)
    dup_email = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Unique Person Name",
            "email": TEST_USER_EMAIL.upper(),
            "password": "StrongPassword!1",
            "confirm_password": "StrongPassword!1",
        },
    )
    assert dup_email.status_code == 409
    assert "email already exists" in dup_email.json()["detail"].lower()

    # Duplicate username / full_name (case-insensitive)
    dup_name = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": TEST_USER_NAME.upper(),
            "email": "brand.new.unique@skillgapradar.dev",
            "password": "StrongPassword!1",
            "confirm_password": "StrongPassword!1",
        },
    )
    assert dup_name.status_code == 409
    assert "username already exists" in dup_name.json()["detail"].lower()

    # Clear login error messages
    unknown_login = client.post(
        "/api/v1/auth/login",
        json={"email": "missing.user@skillgapradar.dev", "password": "SomePassword!1"},
    )
    assert unknown_login.status_code == 401
    assert "account not found" in unknown_login.json()["detail"].lower()

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_USER_EMAIL, "password": "WrongPassword!9"},
    )
    assert wrong_pw.status_code == 401
    assert "incorrect password" in wrong_pw.json()["detail"].lower()

    # Returning user can sign in directly using username (full_name) without OTP
    username_login = client.post(
        "/api/v1/auth/login",
        json={"email": TEST_USER_NAME, "password": TEST_USER_PASS},
    )
    assert username_login.status_code == 200
    assert username_login.json()["user"]["email"] == TEST_USER_EMAIL


def test_firebase_auth_verification_and_owner_preservation(client: TestClient, monkeypatch):
    from app.api.v1 import auth as auth_mod

    # 1. Unconfigured returns 503
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "")
    monkeypatch.setenv("FIREBASE_WEB_API_KEY", "")
    get_settings.cache_clear()
    assert client.get("/api/v1/auth/firebase-config").json()["enabled"] is False
    assert client.post("/api/v1/auth/firebase", json={"id_token": "x" * 30}).status_code == 503

    # 2. Unverified Firebase email rejected with 403
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "demo-proj")
    monkeypatch.setenv("FIREBASE_WEB_API_KEY", "fake-web-key")
    get_settings.cache_clear()
    assert client.get("/api/v1/auth/firebase-config").json()["enabled"] is True

    monkeypatch.setattr(
        auth_mod,
        "_verify_firebase_id_token",
        lambda _tok: {"localId": "fb_u1", "email": "fb.unverified@skillgapradar.dev", "emailVerified": False},
    )
    unver = client.post("/api/v1/auth/firebase", json={"id_token": "y" * 30})
    assert unver.status_code == 403

    # 3. Verified brand-new Firebase user creates a verified Free account
    monkeypatch.setattr(
        auth_mod,
        "_verify_firebase_id_token",
        lambda _tok: {
            "localId": "fb_u2",
            "email": "fb.verified@skillgapradar.dev",
            "emailVerified": True,
            "displayName": "Firebase Learner",
        },
    )
    ok_new = client.post("/api/v1/auth/firebase", json={"id_token": "z" * 30})
    assert ok_new.status_code == 200
    assert ok_new.json()["user"]["is_verified"] is True
    assert ok_new.json()["user"]["is_premium"] is False
    client.delete("/api/v1/users/me", headers={"Authorization": f"Bearer {ok_new.json()['access_token']}"})

    # 4. Verified Firebase login for existing Owner preserves admin + ₹999/yr premium_annual
    monkeypatch.setattr(
        auth_mod,
        "_verify_firebase_id_token",
        lambda _tok: {"localId": "fb_owner", "email": TEST_OWNER_EMAIL, "emailVerified": True},
    )
    ok_owner = client.post("/api/v1/auth/firebase", json={"id_token": "w" * 30})
    assert ok_owner.status_code == 200
    assert ok_owner.json()["user"]["role"] == "admin"
    assert ok_owner.json()["user"]["is_premium"] is True
    get_settings.cache_clear()


def test_public_stale_while_revalidate_and_batched_skills(client: TestClient, monkeypatch):
    from datetime import datetime, timedelta, timezone
    import threading
    import time

    from sqlalchemy import select

    from app.api.v1 import public as public_mod
    from app.models.job import JobListing, JobSkill
    from app.models.skill import Skill
    from app.models.system import ApiSyncLog

    # Seed two live jobs (one verified older, one non-verified newer) and a stale sync log (> 30 min)
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        py_skill = db.scalar(select(Skill).where(Skill.slug == "python"))
        sql_skill = db.scalar(select(Skill).where(Skill.slug == "sql"))
        assert py_skill and sql_skill

        stale_log = ApiSyncLog(
            provider="test_stale",
            status="success",
            started_at=now - timedelta(minutes=90),
            finished_at=now - timedelta(minutes=90),
        )
        j_verified = JobListing(
            source_platform="greenhouse_verified",
            is_simulated=False,
            dedupe_hash="test_swr_verified_hash_001",
            title="Senior Data Engineer",
            company="TestVerifiedCo",
            description="Python SQL pipelines",
            location="Remote",
            is_remote=True,
            employment_type="full_time",
            experience_level="senior",
            application_url="https://example.com/v1",
            posted_at=now - timedelta(days=5),
            fetched_at=now - timedelta(minutes=90),
            is_active=True,
        )
        j_other = JobListing(
            source_platform="remotive",
            is_simulated=False,
            dedupe_hash="test_swr_other_hash_002",
            title="Data Analyst",
            company="TestOtherCo",
            description="SQL dashboards",
            location="Remote",
            is_remote=True,
            employment_type="full_time",
            experience_level="mid",
            application_url="https://example.com/o1",
            posted_at=now - timedelta(hours=2),
            fetched_at=now - timedelta(minutes=90),
            is_active=True,
        )
        db.add_all([stale_log, j_verified, j_other])
        db.flush()
        db.add_all([
            JobSkill(job_id=j_verified.id, skill_id=py_skill.id, is_required=True),
            JobSkill(job_id=j_verified.id, skill_id=sql_skill.id, is_required=True),
            JobSkill(job_id=j_other.id, skill_id=sql_skill.id, is_required=True),
        ])
        db.commit()
        created_ids = (j_verified.id, j_other.id)
        log_id = stale_log.id

    public_mod._invalidate_public_cache()
    sync_started = threading.Event()
    release_sync = threading.Event()
    sync_calls: list[str] = []

    def _slow_sync(_db, query="", limit=25):
        sync_calls.append(query)
        sync_started.set()
        release_sync.wait(timeout=5.0)
        return [{"provider": "mock", "status": "success", "inserted": 0, "deduped": 0}]

    monkeypatch.setattr(public_mod, "sync_all_job_providers", _slow_sync)
    monkeypatch.setattr(public_mod, "_last_live_sync_time", lambda _db: now - timedelta(minutes=90))

    try:
        # Both endpoints must return IMMEDIATELY even though _slow_sync blocks for up to 5s!
        t0 = time.monotonic()
        ov = client.get("/api/v1/public/overview")
        jb = client.get("/api/v1/public/jobs")
        elapsed = time.monotonic() - t0

        assert ov.status_code == 200
        assert jb.status_code == 200
        assert elapsed < 2.0, f"Public endpoints blocked on stale sync ({elapsed:.2f}s)"

        ov_body = ov.json()
        jb_body = jb.json()
        assert ov_body["live_jobs_count"] >= 2
        assert ov_body["syncing_in_background"] is True
        assert jb_body["syncing_in_background"] is True

        # Only ONE background sync should have started across both concurrent calls
        assert sync_started.wait(timeout=1.0)
        assert len(sync_calls) == 1

        # Verified employer sorts first and batched skills_preview is populated accurately
        by_company = {item["company"]: item for item in jb_body["items"]}
        assert jb_body["items"][0]["is_verified_employer"] is True
        assert by_company["TestVerifiedCo"]["skills_preview"] == ["Python", "SQL"]
        assert by_company["TestOtherCo"]["skills_preview"] == ["SQL"]
    finally:
        release_sync.set()
        # Wait briefly for daemon thread cleanup before deleting rows
        deadline = time.monotonic() + 3.0
        while public_mod._is_sync_in_progress() and time.monotonic() < deadline:
            time.sleep(0.05)
        with SessionLocal() as db:
            for jid in created_ids:
                row = db.get(JobListing, jid)
                if row:
                    db.delete(row)
            log_row = db.get(ApiSyncLog, log_id)
            if log_row:
                db.delete(log_row)
            db.commit()
        public_mod._invalidate_public_cache()


def test_bing_verification_and_seo_endpoints(client: TestClient):
    home = client.get("/")
    assert home.status_code == 200
    head_html = home.text.split("</head>")[0]
    assert 'name="msvalidate.01" content="C63BAF5EF61145E9823479454438B680"' in head_html
    assert 'name="google-site-verification" content="80pterDquSA8BiWASmcnW4MDuPjui2oyLEfOcqbPqGo"' in head_html
    assert 'rel="canonical"' in head_html

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Sitemap:" in robots.text and "/sitemap.xml" in robots.text

    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert "<urlset" in sitemap.text
    assert "/privacy</loc>" in sitemap.text
