from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, is_user_premium, require_admin, require_premium
from app.models.job import JobListing, JobSkill
from app.models.skill import CareerRole, Skill
from app.models.user import User, UserProfile
from app.schemas.domain import JobListingOut, JobMatchDetailResponse
from app.services.job_service import sync_all_job_providers
from app.services.matching_service import calculate_job_match

router = APIRouter(prefix="/jobs", tags=["Jobs & Matching"])


def _serialize_job(
    db: Session,
    job: JobListing,
    user: User | None = None,
    premium: bool = False,
) -> JobListingOut:
    skills_by_id = {s.id: s.name for s in db.scalars(select(Skill)).all()}
    js_rows = db.scalars(select(JobSkill).where(JobSkill.job_id == job.id)).all()
    req_names = sorted(skills_by_id[j.skill_id] for j in js_rows if j.is_required and j.skill_id in skills_by_id)
    pref_names = sorted(skills_by_id[j.skill_id] for j in js_rows if not j.is_required and j.skill_id in skills_by_id)
    role_title = None
    if job.classified_role_id:
        r = db.get(CareerRole, job.classified_role_id)
        role_title = r.title if r else None

    match_score = None
    match_locked = False
    if user is not None:
        if premium:
            match_score = calculate_job_match(db, user, job, persist=False)["match_score"]
        else:
            match_locked = True

    return JobListingOut(
        id=job.id,
        title=job.title,
        company=job.company,
        description=job.description,
        location=job.location,
        country=job.country,
        is_remote=job.is_remote,
        employment_type=job.employment_type,
        experience_level=job.experience_level,
        classified_role_id=job.classified_role_id,
        classified_role_title=role_title,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        application_url=job.application_url,
        source_platform=job.source_platform,
        is_simulated=job.is_simulated,
        posted_at=job.posted_at,
        fetched_at=job.fetched_at,
        required_skills=req_names,
        preferred_skills=pref_names,
        match_score=match_score,
        match_locked=match_locked,
    )


@router.get("", response_model=list[JobListingOut])
def search_jobs(
    q: str | None = Query(default=None),
    role_id: uuid.UUID | None = Query(default=None),
    employment_type: str | None = Query(default=None),
    is_remote: bool | None = Query(default=None),
    location: str | None = Query(default=None),
    experience_level: str | None = Query(default=None),
    posted_within_days: int | None = Query(default=None, ge=1, le=365),
    include_simulated: bool = Query(default=False),
    min_match: float | None = Query(default=None, ge=0, le=100),
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    premium = is_user_premium(db, user)
    stmt = select(JobListing).where(JobListing.is_active.is_(True))
    if not include_simulated:
        stmt = stmt.where(JobListing.is_simulated.is_(False))
    if role_id:
        stmt = stmt.where(JobListing.classified_role_id == role_id)
    if employment_type:
        stmt = stmt.where(JobListing.employment_type == employment_type)
    if is_remote is not None:
        stmt = stmt.where(JobListing.is_remote.is_(is_remote))
    if location:
        stmt = stmt.where(JobListing.location.ilike(f"%{location}%"))
    if experience_level:
        stmt = stmt.where(JobListing.experience_level == experience_level)
    if posted_within_days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=posted_within_days)
        stmt = stmt.where(JobListing.posted_at >= cutoff)

    jobs = db.scalars(stmt.order_by(JobListing.posted_at.desc())).all()
    q_low = (q or "").lower().strip()
    out: list[JobListingOut] = []
    for job in jobs:
        if q_low and q_low not in job.title.lower() and q_low not in job.company.lower() and q_low not in job.description.lower():
            continue
        item = _serialize_job(db, job, user=user, premium=premium)
        if min_match is not None and premium and (item.match_score or 0.0) < min_match:
            continue
        out.append(item)
    return out[:limit]


@router.get("/recommended", response_model=list[JobListingOut])
def recommended_jobs(
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    premium = is_user_premium(db, user)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    stmt = select(JobListing).where(JobListing.is_active.is_(True))
    jobs = list(db.scalars(stmt).all())
    if profile and profile.target_role_id:
        role_matches = [j for j in jobs if j.classified_role_id == profile.target_role_id]
        others = [j for j in jobs if j.classified_role_id != profile.target_role_id]
        jobs = role_matches + others

    serialized = [_serialize_job(db, j, user=user, premium=premium) for j in jobs]
    if premium:
        serialized.sort(key=lambda x: -(x.match_score or 0.0))
    return serialized[:limit]


@router.get("/{job_id}", response_model=JobListingOut)
def get_job(job_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(JobListing, job_id)
    if not job or not job.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job listing not found.")
    return _serialize_job(db, job, user=user, premium=is_user_premium(db, user))


@router.get("/{job_id}/match", response_model=JobMatchDetailResponse)
def get_job_match_analysis(
    job_id: uuid.UUID,
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    job = db.get(JobListing, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job listing not found.")
    result = calculate_job_match(db, user, job, persist=True)
    return JobMatchDetailResponse(**result)


@router.post("/sync")
def trigger_job_sync(
    query: str = Query(default="data engineer"),
    limit: int = Query(default=20, ge=1, le=50),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return {"results": sync_all_job_providers(db, query=query, limit=limit)}
