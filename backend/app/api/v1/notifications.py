from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.system import Notification, NotificationPreference
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.domain import NotificationOut, NotificationPreferencesSchema

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
        ).all()
    )


@router.patch("/{notification_id}/read", response_model=MessageResponse)
def mark_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return MessageResponse(message="Notification marked as read.")


@router.get("/preferences", response_model=NotificationPreferencesSchema)
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
    if not prefs:
        prefs = NotificationPreference(user_id=user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.patch("/preferences", response_model=NotificationPreferencesSchema)
def update_preferences(
    payload: NotificationPreferencesSchema,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
    if not prefs:
        prefs = NotificationPreference(user_id=user.id)
        db.add(prefs)
    for k, v in payload.model_dump().items():
        setattr(prefs, k, v)
    db.commit()
    db.refresh(prefs)
    return prefs
