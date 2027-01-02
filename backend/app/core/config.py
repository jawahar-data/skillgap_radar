from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "SkillGap Radar AI"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://10.0.2.2:8000,http://127.0.0.1:8000"

    # Security & JWT
    jwt_secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    rate_limit_per_minute: int = 120

    # Database (PostgreSQL in Docker/prod, SQLite fallback for zero-infra dev)
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'skillgap_radar.db').as_posix()}"

    # Optional Redis
    redis_url: str = ""

    # File Uploads
    upload_dir: str = str(BACKEND_ROOT / "uploads" / "resumes")
    max_resume_size_mb: int = 5

    # Optional single Owner account with ₹999/yr Premium Annual (set via environment variables only — never hardcode!)
    owner_email: str = ""
    owner_name: str = "SkillGap Owner"
    owner_password: str = ""

    # Legacy flag kept false; demo accounts are disabled and cleaned up on startup
    seed_dev_accounts: bool = False

    # External Job Providers
    enable_remotive_sync: bool = True
    enable_arbeitnow_sync: bool = True
    job_sync_timeout_seconds: int = 12
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "in"

    # YouTube Data API v3
    youtube_api_key: str = ""

    # Billing & Subscriptions
    billing_env: str = "sandbox"  # sandbox | google_play
    google_play_package_name: str = "com.skillgapradar.ai"
    google_play_service_account_json: str = ""
    google_play_webhook_secret: str = ""
    premium_monthly_price_inr: int = 149
    premium_annual_price_inr: int = 999

    # Firebase Auth (₹0 email verification + Google Sign-In for all users — no SMTP/domain needed!)
    firebase_project_id: str = ""
    firebase_web_api_key: str = ""
    firebase_auth_domain: str = ""

    # Optional Google OAuth / FCM / Email Delivery (HTTPS APIs recommended on Render Free Tier)
    google_oauth_client_id: str = ""
    fcm_credentials_path: str = ""
    brevo_api_key: str = ""
    mailjet_api_key: str = ""
    mailjet_api_secret: str = ""
    resend_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@skillgapradar.local"

    # Configurable Matching & Priority Weights
    match_weight_required: float = 0.50
    match_weight_preferred: float = 0.20
    match_weight_experience: float = 0.15
    match_weight_semantic: float = 0.15

    gap_weight_demand: float = 0.35
    gap_weight_role_importance: float = 0.30
    gap_weight_prerequisite: float = 0.15
    gap_weight_severity: float = 0.20

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def adzuna_configured(self) -> bool:
        return bool(self.adzuna_app_id and self.adzuna_app_key)

    @property
    def youtube_configured(self) -> bool:
        return bool(self.youtube_api_key)

    @property
    def fcm_configured(self) -> bool:
        return bool(self.fcm_credentials_path)

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_oauth_client_id)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)

    @property
    def firebase_configured(self) -> bool:
        return bool(self.firebase_web_api_key and self.firebase_project_id)

    @property
    def mailjet_configured(self) -> bool:
        return bool(self.mailjet_api_key and self.mailjet_api_secret)

    @property
    def email_configured(self) -> bool:
        return bool(
            self.mailjet_configured
            or self.brevo_api_key
            or self.resend_api_key
            or self.smtp_configured
        )

    @property
    def seed_data_dir(self) -> Path:
        candidate = PROJECT_ROOT / "database" / "seed_data"
        if candidate.exists():
            return candidate
        return Path("/database/seed_data")


@lru_cache
def get_settings() -> Settings:
    return Settings()
