from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1 import (
    admin,
    assessments,
    auth,
    careers,
    jobs,
    notifications,
    public,
    resources,
    resumes,
    roadmap,
    simulator,
    skills,
    subscriptions,
    users,
)
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.core.rate_limiter import SlidingWindowRateLimiter
from app.services.seed_service import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Initialize schema and idempotent seed data on startup for zero-infra MVP execution.
    init_db()
    with SessionLocal() as db:
        seed_database(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} API",
        version="1.0.0",
        description=(
            "Adaptive Career Intelligence Platform backend. "
            "Provides JWT authentication, resume skill extraction, NetworkX skill dependency graphs, "
            "authorised job discovery, skill-gap analysis, course/YouTube ranking, adaptive roadmaps, "
            "skill assessments, what-if simulator, subscriptions, and RBAC admin APIs."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SlidingWindowRateLimiter, requests_per_minute=settings.rate_limit_per_minute)

    api_v1 = APIRouter(prefix=settings.api_v1_prefix)
    api_v1.include_router(public.router)
    api_v1.include_router(auth.router)
    api_v1.include_router(users.router)
    api_v1.include_router(resumes.router)
    api_v1.include_router(careers.router)
    api_v1.include_router(skills.router)
    api_v1.include_router(jobs.router)
    api_v1.include_router(resources.router)
    api_v1.include_router(roadmap.router)
    api_v1.include_router(assessments.router)
    api_v1.include_router(simulator.router)
    api_v1.include_router(subscriptions.router)
    api_v1.include_router(notifications.router)
    api_v1.include_router(admin.router)
    app.include_router(api_v1)

    static_dir = Path(__file__).resolve().parent / "static"
    static_index = static_dir / "index.html"
    static_privacy = static_dir / "privacy.html"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    def root():
        return FileResponse(
            static_index,
            media_type="text/html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    @app.get("/privacy", include_in_schema=False)
    @app.get("/delete-account", include_in_schema=False)
    def privacy_policy():
        return FileResponse(
            static_privacy,
            media_type="text/html",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/app", include_in_schema=False)
    def web_app_preview():
        return FileResponse(
            static_index,
            media_type="text/html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    @app.get("/health", tags=["System"])
    def health_check():
        db_ok = True
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            db_ok = False
        return {
            "status": "ok" if db_ok else "degraded",
            "app": settings.app_name,
            "environment": settings.app_env,
            "database_connected": db_ok,
            "billing_env": settings.billing_env,
            "providers": {
                "remotive_enabled": settings.enable_remotive_sync,
                "arbeitnow_enabled": settings.enable_arbeitnow_sync,
                "adzuna_configured": settings.adzuna_configured,
                "youtube_configured": settings.youtube_configured,
                "google_oauth_configured": settings.google_oauth_configured,
                "firebase_configured": settings.firebase_configured,
                "fcm_configured": settings.fcm_configured,
                "smtp_configured": settings.smtp_configured,
                "mailjet_configured": settings.mailjet_configured,
                "brevo_configured": bool(settings.brevo_api_key),
                "resend_configured": bool(settings.resend_api_key),
                "email_configured": settings.email_configured,
            },
        }

    return app


app = create_app()
