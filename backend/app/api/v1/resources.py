from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_premium
from app.models.learning import LearningResource, ResourceSkill
from app.models.skill import Skill
from app.models.user import User
from app.providers.youtube_provider import YouTubeProvider
from app.schemas.domain import LearningResourceOut
from app.services.resource_service import rank_learning_resources

router = APIRouter(prefix="/resources", tags=["Learning Resources"])


@router.get("", response_model=list[LearningResourceOut])
def list_resources(
    skill_id: uuid.UUID | None = Query(default=None),
    free_only: bool | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    language: str | None = Query(default=None),
    max_budget: float | None = Query(default=None, ge=0),
    max_duration: float | None = Query(default=None, ge=0),
    provider: str | None = Query(default=None),
    certificate_only: bool = Query(default=False),
    resource_type: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    return rank_learning_resources(
        db=db,
        user=user,
        skill_id=skill_id,
        free_only=free_only,
        difficulty=difficulty,
        language=language,
        max_budget=max_budget,
        max_duration=max_duration,
        provider=provider,
        certificate_only=certificate_only,
        resource_type=resource_type,
        limit=limit,
    )


@router.get("/courses", response_model=list[LearningResourceOut])
def list_recommended_courses(
    skill_id: uuid.UUID | None = Query(default=None),
    free_only: bool | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    language: str | None = Query(default=None),
    max_budget: float | None = Query(default=None, ge=0),
    max_duration: float | None = Query(default=None, ge=0),
    provider: str | None = Query(default=None),
    certificate_only: bool = Query(default=False),
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    items = rank_learning_resources(
        db=db,
        user=user,
        skill_id=skill_id,
        free_only=free_only,
        difficulty=difficulty,
        language=language,
        max_budget=max_budget,
        max_duration=max_duration,
        provider=provider,
        certificate_only=certificate_only,
        limit=limit,
    )
    return [i for i in items if i.resource_type not in ("youtube_video", "youtube_playlist")]


@router.get("/youtube")
def get_youtube_recommendations(
    skill: str = Query(min_length=1, max_length=100),
    level: str = Query(default="beginner", pattern="^(beginner|intermediate|advanced)$"),
    language: str = Query(default="English", max_length=40),
    max_results: int = Query(default=8, ge=1, le=15),
    _user: User = Depends(require_premium),
):
    provider = YouTubeProvider()
    try:
        return provider.search_videos(skill_name=skill, level=level, language=language, max_results=max_results)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"YouTube API request failed: {exc}",
        ) from exc


@router.get("/{resource_id}", response_model=LearningResourceOut)
def get_resource_detail(
    resource_id: uuid.UUID,
    _user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    res = db.get(LearningResource, resource_id)
    if not res or not res.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning resource not found.")
    links = db.scalars(select(ResourceSkill).where(ResourceSkill.resource_id == res.id)).all()
    skill_names = []
    for l in links:
        sk = db.get(Skill, l.skill_id)
        if sk:
            skill_names.append(sk.name)
    notes = []
    if res.rating is None:
        notes.append("Rating unavailable")
    if not res.is_free and res.price is None:
        notes.append("Price unavailable")
    return LearningResourceOut(
        id=res.id,
        title=res.title,
        provider=res.provider,
        resource_type=res.resource_type,
        instructor=res.instructor,
        description=res.description,
        difficulty=res.difficulty,
        duration_hours=res.duration_hours,
        language=res.language,
        is_free=res.is_free,
        price=res.price,
        currency=res.currency,
        rating=res.rating,
        rating_count=res.rating_count,
        has_certificate=res.has_certificate,
        url=res.url,
        thumbnail_url=res.thumbnail_url,
        is_simulated=res.is_simulated,
        skills=sorted(skill_names),
        availability_note="; ".join(notes) if notes else None,
        published_at=res.published_at,
    )
