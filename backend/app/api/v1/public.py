from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import logging
import threading
import time
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, desc, func, or_, select
from sqlalchemy.orm import Session, defer

from app.core.database import SessionLocal, get_db
from app.models.job import JobListing, JobSkill
from app.models.skill import CareerRole, Skill
from app.models.system import ApiSyncLog
from app.services.job_service import sync_all_job_providers

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/public", tags=["Public Live Jobs"])

VERIFIED_SOURCES = {"greenhouse_verified", "lever_verified"}
STALE_AFTER = timedelta(minutes=30)
CACHE_TTL_SECONDS = 30.0

_sync_lock = threading.Lock()
_sync_in_progress = False
_cache_lock = threading.Lock()
_overview_cache: tuple[float, dict[str, Any]] | None = None
_jobs_cache: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}


def _is_verified_source(source: str) -> bool:
    return source in VERIFIED_SOURCES


def _invalidate_public_cache() -> None:
    global _overview_cache
    with _cache_lock:
        _overview_cache = None
        _jobs_cache.clear()


def _get_cached_overview() -> dict[str, Any] | None:
    with _cache_lock:
        if _overview_cache and (time.monotonic() - _overview_cache[0]) < CACHE_TTL_SECONDS:
            return _overview_cache[1]
    return None


def _set_cached_overview(payload: dict[str, Any]) -> None:
    global _overview_cache
    with _cache_lock:
        _overview_cache = (time.monotonic(), payload)


def _get_cached_jobs(key: tuple[Any, ...]) -> dict[str, Any] | None:
    with _cache_lock:
        entry = _jobs_cache.get(key)
        if entry and (time.monotonic() - entry[0]) < CACHE_TTL_SECONDS:
            return entry[1]
    return None


def _set_cached_jobs(key: tuple[Any, ...], payload: dict[str, Any]) -> None:
    with _cache_lock:
        if len(_jobs_cache) > 64:
            _jobs_cache.clear()
        _jobs_cache[key] = (time.monotonic(), payload)


def _is_sync_in_progress() -> bool:
    with _sync_lock:
        return _sync_in_progress


def _run_background_sync(query: str = "", limit: int = 25) -> None:
    global _sync_in_progress
    try:
        with SessionLocal() as bg_db:
            sync_all_job_providers(bg_db, query=query, limit=limit)
        _invalidate_public_cache()
    except Exception:
        logger.exception("Background live job sync failed")
    finally:
        with _sync_lock:
            _sync_in_progress = False


def _trigger_background_sync(query: str = "", limit: int = 25) -> bool:
    """Start a single non-blocking daemon sync if none is already running."""
    global _sync_in_progress
    with _sync_lock:
        if _sync_in_progress:
            return False
        _sync_in_progress = True
    t = threading.Thread(
        target=_run_background_sync,
        kwargs={"query": query, "limit": limit},
        daemon=True,
        name="public-live-job-sync",
    )
    t.start()
    return True


def _run_sync_now(db: Session, query: str = "", limit: int = 25) -> list[dict]:
    """Run synchronous provider sync with cache invalidation and overlap guard."""
    global _sync_in_progress
    with _sync_lock:
        if _sync_in_progress:
            return []
        _sync_in_progress = True
    try:
        results = sync_all_job_providers(db, query=query, limit=limit)
        _invalidate_public_cache()
        return results
    finally:
        with _sync_lock:
            _sync_in_progress = False


def _last_live_sync_time(db: Session) -> datetime | None:
    ts = db.scalar(
        select(ApiSyncLog.finished_at)
        .where(ApiSyncLog.status == "success", ApiSyncLog.finished_at.is_not(None))
        .order_by(desc(ApiSyncLog.finished_at))
        .limit(1)
    )
    if not ts:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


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
    limit: int = 25,
    *,
    last_sync: datetime | None = None,
    count: int | None = None,
) -> tuple[list[dict], bool]:
    """Serve cached DB rows immediately (stale-while-revalidate).

    Only blocks synchronously when DB is completely empty or refresh=true.
    Returns (sync_results, syncing_in_background).
    """
    if refresh:
        return _run_sync_now(db, query=query or "", limit=limit), False

    if count is None:
        count = _live_job_count(db)
    if last_sync is None:
        last_sync = _last_live_sync_time(db)

    stale = last_sync is None or (datetime.now(timezone.utc) - last_sync) > STALE_AFTER
    if count == 0:
        return _run_sync_now(db, query=query or "", limit=limit), False
    if stale:
        started = _trigger_background_sync(query=query or "", limit=limit)
        return [], (started or _is_sync_in_progress())
    return [], _is_sync_in_progress()


@router.get("/overview")
def public_overview(
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if not refresh:
        cached = _get_cached_overview()
        if cached is not None:
            return cached

    last_sync = _last_live_sync_time(db)
    count = _live_job_count(db)
    sync_results, syncing_bg = _ensure_live_data(
        db, query="", refresh=refresh, limit=25, last_sync=last_sync, count=count
    )
    if sync_results:
        last_sync = _last_live_sync_time(db)

    # Select only lightweight columns — never pull multi-KB job descriptions for overview stats
    live_rows = db.execute(
        select(
            JobListing.title,
            JobListing.company,
            JobListing.source_platform,
            JobListing.is_remote,
            JobListing.classified_role_id,
        ).where(JobListing.is_active.is_(True), JobListing.is_simulated.is_(False))
    ).all()

    companies = {row.company.strip().lower() for row in live_rows if row.company}
    sources = Counter(row.source_platform for row in live_rows)
    remote_count = sum(1 for row in live_rows if row.is_remote)
    verified_count = sum(1 for row in live_rows if _is_verified_source(row.source_platform))
    verified_companies = sorted({row.company for row in live_rows if _is_verified_source(row.source_platform)})

    # Derive live roles dynamically from actual ingested jobs — NOT preloaded static roles
    role_counts: Counter[str] = Counter()
    roles_by_id = dict(db.execute(select(CareerRole.id, CareerRole.title)).all())
    for row in live_rows:
        if row.classified_role_id and row.classified_role_id in roles_by_id:
            role_counts[roles_by_id[row.classified_role_id]] += 1
        else:
            # Fallback to normalized headline keyword from real job title
            tl = (row.title or "").lower()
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

    payload = {
        "is_live": True,
        "live_jobs_count": len(live_rows),
        "verified_jobs_count": verified_count,
        "verified_companies": verified_companies,
        "companies_count": len(companies),
        "remote_jobs_count": remote_count,
        "sources": [{"name": k, "count": v} for k, v in sources.most_common()],
        "top_roles": [{"title": k, "count": v} for k, v in role_counts.most_common(8)],
        "last_synced_at": last_sync.isoformat() if last_sync else None,
        "syncing_in_background": syncing_bg,
        "sync_results": sync_results,
    }
    if len(live_rows) > 0 and not syncing_bg:
        _set_cached_overview(payload)
    return payload


def _build_public_jobs_stmt(
    q_low: str,
    location: str | None,
    is_remote: bool | None,
    employment_type: str | None,
    verified_only: bool,
):
    verified_rank = case(
        (JobListing.source_platform.in_(tuple(VERIFIED_SOURCES)), 1),
        else_=0,
    )
    stmt = (
        select(JobListing)
        .options(defer(JobListing.description))
        .where(
            JobListing.is_active.is_(True),
            JobListing.is_simulated.is_(False),
        )
    )
    if is_remote is not None:
        stmt = stmt.where(JobListing.is_remote.is_(is_remote))
    if employment_type:
        stmt = stmt.where(JobListing.employment_type == employment_type)
    if verified_only:
        stmt = stmt.where(JobListing.source_platform.in_(tuple(VERIFIED_SOURCES)))
    if location:
        stmt = stmt.where(JobListing.location.ilike(f"%{location}%"))
    if q_low:
        pattern = f"%{q_low}%"
        stmt = stmt.where(
            or_(
                JobListing.title.ilike(pattern),
                JobListing.company.ilike(pattern),
                JobListing.location.ilike(pattern),
                JobListing.description.ilike(pattern),
            )
        )
    return stmt.order_by(
        desc(verified_rank),
        desc(JobListing.posted_at).nulls_last(),
        desc(JobListing.fetched_at),
    )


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
    q_low = (q or "").lower().strip()
    cache_key = (q_low, (location or "").lower().strip(), is_remote, employment_type or "", verified_only, limit)
    if not refresh:
        cached = _get_cached_jobs(cache_key)
        if cached is not None:
            return cached

    last_sync = _last_live_sync_time(db)
    total_live = _live_job_count(db)
    sync_results, syncing_bg = _ensure_live_data(
        db, query=(q or ""), refresh=refresh, limit=25, last_sync=last_sync, count=total_live
    )
    if sync_results:
        last_sync = _last_live_sync_time(db)
        total_live = _live_job_count(db)

    stmt = _build_public_jobs_stmt(q_low, location, is_remote, employment_type, verified_only)
    page_jobs = list(db.scalars(stmt.limit(limit)).all())

    # If user searched for a fresh term with zero DB hits, try fetching live results for that term right now
    if q_low and not page_jobs and not refresh:
        extra_sync = _run_sync_now(db, query=q.strip(), limit=20)
        if extra_sync:
            sync_results.extend(extra_sync)
            last_sync = _last_live_sync_time(db)
            total_live = _live_job_count(db)
            page_jobs = list(db.scalars(stmt.limit(limit)).all())

    # Single batched query for JobSkill + Skill names (eliminates N+1 remote DB round-trips)
    skills_by_job_id: dict[Any, list[str]] = {}
    job_ids = [j.id for j in page_jobs]
    if job_ids:
        seen_skills: dict[Any, set[str]] = defaultdict(set)
        skill_rows = db.execute(
            select(JobSkill.job_id, Skill.name)
            .join(Skill, Skill.id == JobSkill.skill_id)
            .where(JobSkill.job_id.in_(job_ids))
        ).all()
        for jid, sname in skill_rows:
            seen_skills[jid].add(sname)
        skills_by_job_id = {jid: sorted(names) for jid, names in seen_skills.items()}

    role_ids = {j.classified_role_id for j in page_jobs if j.classified_role_id}
    roles_by_id = (
        dict(db.execute(select(CareerRole.id, CareerRole.title).where(CareerRole.id.in_(role_ids))).all())
        if role_ids
        else {}
    )

    items = []
    for j in page_jobs:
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
                "skills_preview": skills_by_job_id.get(j.id, [])[:5],
                # Full description is strictly gated behind authentication!
                "description_locked": True,
            }
        )

    # Ensure verified renowned employers first, then newest posted_at first (consistent cross-DB NULL handling)
    items.sort(key=lambda x: (1 if x["is_verified_employer"] else 0, x["posted_at"] or ""), reverse=True)
    payload = {
        "count": len(items),
        "total_live_in_db": total_live,
        "last_synced_at": last_sync.isoformat() if last_sync else None,
        "syncing_in_background": syncing_bg,
        "sync_results": sync_results,
        "items": items,
    }
    if total_live > 0 and not syncing_bg:
        _set_cached_jobs(cache_key, payload)
    return payload


@router.post("/sync")
def public_sync_live_jobs(
    q: str = Query(default=""),
    limit: int = Query(default=25, ge=1, le=40),
    db: Session = Depends(get_db),
):
    results = _run_sync_now(db, query=q.strip(), limit=limit)
    return {
        "results": results,
        "total_live_in_db": _live_job_count(db),
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
