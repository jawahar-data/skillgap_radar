from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.job import JobListing, JobSkill
from app.models.skill import CareerRole, RoleSkill
from app.models.system import ApiSyncLog
from app.providers.job_providers.adzuna import AdzunaProvider
from app.providers.job_providers.arbeitnow import ArbeitnowProvider
from app.providers.job_providers.base import NormalizedJob
from app.providers.job_providers.greenhouse import GreenhouseVerifiedProvider
from app.providers.job_providers.jobicy import JobicyProvider
from app.providers.job_providers.remotive import RemotiveProvider
from app.providers.job_providers.themuse import TheMuseProvider
from app.services.skill_engine import extract_skills_from_text


def compute_dedupe_hash(title: str, company: str, location: str, source: str = "") -> str:
    norm = f"{title.strip().lower()}|{company.strip().lower()}|{location.strip().lower()}"
    if source == "sample_demo":
        norm = f"sample_demo|{norm}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def classify_job_role(db: Session, title: str, skill_ids: set[uuid.UUID]) -> uuid.UUID | None:
    roles = db.scalars(select(CareerRole).where(CareerRole.is_active.is_(True))).all()
    if not roles:
        return None
    title_low = title.lower()
    # Direct title hit first
    for role in roles:
        if role.title.lower() in title_low:
            return role.id

    # Fallback: highest overlap with role_skills
    best_role_id: uuid.UUID | None = None
    best_score = 0.0
    for role in roles:
        rs_ids = {rs.skill_id for rs in db.scalars(select(RoleSkill).where(RoleSkill.role_id == role.id)).all()}
        if not rs_ids:
            continue
        overlap = len(skill_ids & rs_ids) / len(rs_ids)
        if overlap > best_score and overlap >= 0.25:
            best_score = overlap
            best_role_id = role.id
    return best_role_id


def ingest_normalized_jobs(db: Session, jobs: list[NormalizedJob]) -> tuple[int, int]:
    """Insert unique jobs, extract skills, classify role. Returns (inserted, deduped)."""
    inserted = 0
    deduped = 0
    for item in jobs:
        dhash = compute_dedupe_hash(item.title, item.company, item.location, item.source_platform)
        if db.scalar(select(JobListing).where(JobListing.dedupe_hash == dhash)):
            deduped += 1
            continue

        extracted = extract_skills_from_text(db, f"{item.title}\n{item.description}", use_semantic_fallback=False)
        skill_ids = {e["skill_id"] for e in extracted}
        role_id = classify_job_role(db, item.title, skill_ids)

        job = JobListing(
            external_id=item.external_id,
            source_platform=item.source_platform,
            is_simulated=item.is_simulated,
            dedupe_hash=dhash,
            title=item.title[:220],
            company=item.company[:160],
            description=item.description,
            location=item.location[:160],
            country=item.country,
            is_remote=item.is_remote,
            employment_type=item.employment_type,
            experience_level=item.experience_level,
            classified_role_id=role_id,
            salary_min=item.salary_min,
            salary_max=item.salary_max,
            salary_currency=item.salary_currency,
            application_url=item.application_url[:700],
            posted_at=item.posted_at,
            fetched_at=datetime.now(timezone.utc),
        )
        db.add(job)
        db.flush()
        for e in extracted:
            db.add(JobSkill(job_id=job.id, skill_id=e["skill_id"], is_required=True))
        inserted += 1
    db.commit()
    return inserted, deduped


def sync_all_job_providers(db: Session, query: str = "", limit: int = 40) -> list[dict]:
    settings = get_settings()
    providers = [
        GreenhouseVerifiedProvider(),
        RemotiveProvider(),
        ArbeitnowProvider(),
        JobicyProvider(),
        TheMuseProvider(),
        AdzunaProvider(),
    ]
    summary: list[dict] = []

    for provider in providers:
        log = ApiSyncLog(provider=provider.name, status="running", started_at=datetime.now(timezone.utc))
        db.add(log)
        db.flush()
        if provider.name == "adzuna" and not settings.adzuna_configured:
            log.status = "skipped"
            log.error_message = "ADZUNA_APP_ID / ADZUNA_APP_KEY not configured"
            log.finished_at = datetime.now(timezone.utc)
            db.commit()
            summary.append({"provider": provider.name, "status": "skipped", "inserted": 0, "deduped": 0})
            continue
        try:
            fetched = provider.fetch_jobs(query=query, limit=limit)
            inserted, deduped = ingest_normalized_jobs(db, fetched)
            log.status = "success"
            log.records_fetched = len(fetched)
            log.records_inserted = inserted
            log.records_deduped = deduped
            log.finished_at = datetime.now(timezone.utc)
            db.commit()
            summary.append({
                "provider": provider.name,
                "status": "success",
                "fetched": len(fetched),
                "inserted": inserted,
                "deduped": deduped,
            })
        except Exception as exc:
            db.rollback()
            err_msg = str(exc)[:1000]
            # Treat temporary upstream 429/403 rate limits as skipped instead of scary outage alerts
            is_transient = any(code in err_msg for code in ("429", "403", "timed out"))
            log_status = "skipped" if is_transient else "failed"
            err_log = ApiSyncLog(
                provider=provider.name,
                status=log_status,
                error_message=err_msg,
                started_at=log.started_at,
                finished_at=datetime.now(timezone.utc),
            )
            db.add(err_log)
            db.commit()
            summary.append({"provider": provider.name, "status": log_status, "error": err_msg[:300]})
    return summary
