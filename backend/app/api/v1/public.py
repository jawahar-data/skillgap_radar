from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.job import JobListing, JobSkill
from app.models.skill import CareerRole, Skill
from app.models.system import ApiSyncLog
from app.services.job_service import sync_all_job_providers

router = APIRouter(prefix="/public", tags=["Public Live Jobs"])


def _last_live_sync_time(db: Session) -> datetime | None:
    log = db.scalar(
        select(ApiSyncLog)
        .where(ApiSyncLog.status == "success")
        .order_by(desc(ApiSyncLog.finished_at))
    )
    if not log or not log.finished_at:
        return None
    ts = log.finished_at
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


VERIFIED_SOURCES = {"greenhouse_verified", "lever_verified"}


def _is_verified_source(source: str) -> bool:
    return source in VERIFIED_SOURCES


def _live_job_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(JobListing.id)).where(
                JobListing.is_active.is_(True),
                JobListing.is_simulated.is_(False),
            )
        )
        or 0
    )


def _ensure_live_data(
    db: Session,
    query: str = "",
    refresh: bool = False,
    limit: int = 45,
) -> list[dict]:
    """Fetch fresh live listings from authorised APIs when DB is empty, stale (>30m), or refresh=true."""
    last_sync = _last_live_sync_time(db)
    count = _live_job_count(db)
    stale = last_sync is None or (datetime.now(timezone.utc) - last_sync) > timedelta(minutes=30)
    if refresh or count == 0 or stale:
        return sync_all_job_providers(db, query=query or "", limit=limit)
    return []


@router.get("/overview")
def public_overview(
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    sync_results = _ensure_live_data(db, query="", refresh=refresh, limit=25)

    live_jobs = db.scalars(
        select(JobListing).where(JobListing.is_active.is_(True), JobListing.is_simulated.is_(False))
    ).all()

    companies = {j.company.strip().lower() for j in live_jobs if j.company}
    sources = Counter(j.source_platform for j in live_jobs)
    remote_count = sum(1 for j in live_jobs if j.is_remote)
    verified_count = sum(1 for j in live_jobs if _is_verified_source(j.source_platform))
    verified_companies = sorted({j.company for j in live_jobs if _is_verified_source(j.source_platform)})

    # Derive live roles dynamically from actual ingested jobs — NOT preloaded static roles
    role_counts: Counter[str] = Counter()
    roles_by_id = {r.id: r.title for r in db.scalars(select(CareerRole)).all()}
    for j in live_jobs:
        if j.classified_role_id and j.classified_role_id in roles_by_id:
            role_counts[roles_by_id[j.classified_role_id]] += 1
        else:
            # Fallback to normalized headline keyword from real job title
            tl = j.title.lower()
            if "data engineer" in tl:
                role_counts["Data Engineer"] += 1
            elif "software" in tl or "developer" in tl:
                role_counts["Software / Developer"] += 1
            elif "data analyst" in tl or "analytics" in tl:
                role_counts["Analytics"] += 1
            elif "machine learning" in tl or " ai " in f" {tl} ":
                role_counts["AI & Machine Learning"] += 1
            elif "devops" in tl or "cloud" in tl or "sre" in tl:
                role_counts["Cloud & DevOps"] += 1
            elif "product" in tl:
                role_counts["Product"] += 1
            elif "design" in tl or "ux" in tl:
                role_counts["Design"] += 1
            elif "marketing" in tl or "sales" in tl:
                role_counts["Business & Growth"] += 1
            else:
                role_counts["Other Live Roles"] += 1

    last_sync = _last_live_sync_time(db)
    return {
        "is_live": True,
        "live_jobs_count": len(live_jobs),
        "verified_jobs_count": verified_count,
        "verified_companies": verified_companies,
        "companies_count": len(companies),
        "remote_jobs_count": remote_count,
        "sources": [{"name": k, "count": v} for k, v in sources.most_common()],
        "top_roles": [{"title": k, "count": v} for k, v in role_counts.most_common(8)],
        "last_synced_at": last_sync.isoformat() if last_sync else None,
        "sync_results": sync_results,
    }


@router.get("/jobs")
def public_live_jobs(
    q: str | None = Query(default=None),
    location: str | None = Query(default=None),
    is_remote: bool | None = Query(default=None),
    employment_type: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    refresh: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Public live job summaries ONLY (no preloaded simulated data; full description requires Sign In)."""
    sync_results = _ensure_live_data(db, query=(q or ""), refresh=refresh, limit=25)

    stmt = select(JobListing).where(
        JobListing.is_active.is_(True),
        JobListing.is_simulated.is_(False),
    )
    if is_remote is not None:
        stmt = stmt.where(JobListing.is_remote.is_(is_remote))
    if employment_type:
        stmt = stmt.where(JobListing.employment_type == employment_type)
    if verified_only:
        stmt = stmt.where(JobListing.source_platform.in_(tuple(VERIFIED_SOURCES)))
    if location:
        stmt = stmt.where(JobListing.location.ilike(f"%{location}%"))

    jobs = list(db.scalars(stmt.order_by(desc(JobListing.posted_at), desc(JobListing.fetched_at))).all())

    q_low = (q or "").lower().strip()
    filtered = [
        j for j in jobs
        if not q_low
        or q_low in j.title.lower()
        or q_low in j.company.lower()
        or q_low in j.location.lower()
        or q_low in (j.description or "").lower()
    ]

    # If user searched for a fresh term with zero DB hits, try fetching live results for that term right now
    if q_low and not filtered and not refresh:
        extra_sync = sync_all_job_providers(db, query=q.strip(), limit=20)
        sync_results.extend(extra_sync)
        jobs = list(db.scalars(stmt.order_by(desc(JobListing.posted_at), desc(JobListing.fetched_at))).all())
        filtered = [
            j for j in jobs
            if q_low in j.title.lower()
            or q_low in j.company.lower()
            or q_low in j.location.lower()
            or q_low in (j.description or "").lower()
        ]

    skills_by_id = {s.id: s.name for s in db.scalars(select(Skill)).all()}
    roles_by_id = {r.id: r.title for r in db.scalars(select(CareerRole)).all()}

    items = []
    for j in filtered[:limit]:
        js_rows = db.scalars(select(JobSkill).where(JobSkill.job_id == j.id)).all()
        extracted_skills = sorted({skills_by_id[js.skill_id] for js in js_rows if js.skill_id in skills_by_id})
        items.append(
            {
                "id": str(j.id),
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "is_remote": j.is_remote,
                "employment_type": j.employment_type,
                "experience_level": j.experience_level,
                "classified_role_title": roles_by_id.get(j.classified_role_id) if j.classified_role_id else None,
                "salary_min": j.salary_min,
                "salary_max": j.salary_max,
                "salary_currency": j.salary_currency,
                "source_platform": j.source_platform,
                "is_verified_employer": _is_verified_source(j.source_platform),
                "is_simulated": False,
                "application_url": j.application_url,
                "posted_at": j.posted_at.isoformat() if j.posted_at else None,
                "fetched_at": j.fetched_at.isoformat() if j.fetched_at else None,
                "skills_preview": extracted_skills[:5],
                # Full description is strictly gated behind authentication!
                "description_locked": True,
            }
        )

    # Sort verified renowned employers first, then newest posted_at first
    items.sort(key=lambda x: (1 if x["is_verified_employer"] else 0, x["posted_at"] or ""), reverse=True)
    last_sync = _last_live_sync_time(db)
    return {
        "count": len(items),
        "total_live_in_db": _live_job_count(db),
        "last_synced_at": last_sync.isoformat() if last_sync else None,
        "sync_results": sync_results,
        "items": items,
    }


@router.post("/sync")
def public_sync_live_jobs(
    q: str = Query(default=""),
    limit: int = Query(default=25, ge=1, le=40),
    db: Session = Depends(get_db),
):
    results = sync_all_job_providers(db, query=q.strip(), limit=limit)
    return {
        "results": results,
        "total_live_in_db": _live_job_count(db),
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
