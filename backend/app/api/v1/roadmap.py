from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_premium
from app.models.learning import LearningPath
from app.models.user import User
from app.schemas.domain import RoadmapGenerateRequest, RoadmapResponse, RoadmapTaskOut, TaskUpdateRequest
from app.services.roadmap_service import generate_learning_roadmap, serialize_roadmap, update_task_progress

router = APIRouter(prefix="/roadmap", tags=["Learning Roadmap"])


@router.post("/generate", response_model=RoadmapResponse, status_code=status.HTTP_201_CREATED)
def generate_roadmap(
    payload: RoadmapGenerateRequest,
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    return generate_learning_roadmap(
        db=db,
        user=user,
        target_role_id=payload.target_role_id,
        weekly_hours=payload.weekly_hours,
        target_date=payload.target_date,
        include_optional=payload.include_optional,
    )


@router.get("", response_model=RoadmapResponse)
def get_active_roadmap(
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    path = db.scalar(
        select(LearningPath)
        .where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))
        .order_by(LearningPath.created_at.desc())
    )
    if not path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active roadmap yet. Analyze a job description or click Generate Roadmap.",
        )
    return serialize_roadmap(db, user, path)


@router.delete("")
def clear_active_roadmap(
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    paths = db.scalars(select(LearningPath).where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))).all()
    for p in paths:
        p.is_active = False
    db.commit()
    return {"message": "Active roadmap cleared. Analyze a new job description to generate a fresh one."}


@router.get("/tasks", response_model=list[RoadmapTaskOut])
def get_roadmap_tasks(
    status_filter: str | None = Query(default=None, alias="status"),
    week_number: int | None = Query(default=None, ge=1),
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    roadmap = get_active_roadmap(user=user, db=db)
    tasks = [t for ph in roadmap.phases for t in ph.tasks]
    if status_filter:
        tasks = [t for t in tasks if t.status == status_filter]
    if week_number is not None:
        tasks = [t for t in tasks if t.week_number == week_number]
    return tasks


@router.patch("/tasks/{task_id}")
def patch_roadmap_task(
    task_id: uuid.UUID,
    payload: TaskUpdateRequest,
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    result = update_task_progress(
        db=db,
        user=user,
        task_id=task_id,
        new_status=payload.status,
        hours_spent=payload.hours_spent,
        notes=payload.notes,
    )
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap task not found.")
    return result
