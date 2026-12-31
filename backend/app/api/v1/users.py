from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, is_user_premium
from app.models.assessment import AssessmentAttempt
from app.models.resume import Resume
from app.models.skill import CareerRole, Skill, UserSkill
from app.models.subscription import Subscription, SubscriptionPlan
from app.models.system import AuditLog
from app.models.user import User, UserProfile
from app.schemas.auth import (
    MessageResponse,
    UserMeResponse,
    UserProfileSchema,
    UserSummary,
    UserUpdateRequest,
)

router = APIRouter(prefix="/users", tags=["User Profile"])


def _build_me(db: Session, user: User) -> UserMeResponse:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if not profile:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    role_title = None
    if profile.target_role_id:
        role = db.get(CareerRole, profile.target_role_id)
        role_title = role.title if role else None

    user_skills = db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    verified_count = sum(1 for us in user_skills if us.is_verified)

    latest_sub = db.scalar(
        select(Subscription)
        .where(Subscription.user_id == user.id, Subscription.status.in_(("active", "grace_period")))
        .order_by(Subscription.created_at.desc())
    )
    plan_code = "free"
    sub_status = "active"
    if latest_sub:
        plan = db.get(SubscriptionPlan, latest_sub.plan_id)
        if plan:
            plan_code = plan.code
        sub_status = latest_sub.status

    return UserMeResponse(
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            country=user.country,
            preferred_language=user.preferred_language,
            role=user.role,
            is_verified=user.is_verified,
            is_premium=is_user_premium(db, user),
            created_at=user.created_at,
        ),
        profile=UserProfileSchema(
            education=profile.education,
            experience_level=profile.experience_level,
            years_of_experience=profile.years_of_experience,
            target_role_id=profile.target_role_id,
            target_role_title=role_title,
            preferred_location=profile.preferred_location,
            work_mode=profile.work_mode,
            employment_type=profile.employment_type,
            weekly_hours=profile.weekly_hours,
            learning_budget=profile.learning_budget,
            budget_currency=profile.budget_currency,
            learning_language=profile.learning_language,
            target_date=profile.target_date,
            resume_consent=profile.resume_consent,
            bio=profile.bio,
        ),
        skills_count=len(user_skills),
        verified_skills_count=verified_count,
        subscription_plan_code=plan_code,
        subscription_status=sub_status,
    )


@router.get("/me", response_model=UserMeResponse)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_me(db, user)


@router.patch("/me", response_model=UserMeResponse)
def update_me(
    payload: UserUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if not profile:
        profile = UserProfile(user_id=user.id)
        db.add(profile)

    data = payload.model_dump(exclude_unset=True)
    for field in ("full_name", "country", "preferred_language"):
        if field in data:
            setattr(user, field, data[field])

    if "target_role_id" in data and data["target_role_id"] is not None:
        role = db.get(CareerRole, data["target_role_id"])
        if not role or not role.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected career role not found.")

    profile_fields = {
        "education",
        "experience_level",
        "years_of_experience",
        "target_role_id",
        "preferred_location",
        "work_mode",
        "employment_type",
        "weekly_hours",
        "learning_budget",
        "budget_currency",
        "learning_language",
        "target_date",
        "resume_consent",
        "bio",
    }
    for field in profile_fields:
        if field in data:
            setattr(profile, field, data[field])

    db.commit()
    db.refresh(user)
    return _build_me(db, user)


@router.get("/me/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    me = _build_me(db, user)
    skills = []
    for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all():
        sk = db.get(Skill, us.skill_id)
        skills.append({
            "skill": sk.name if sk else str(us.skill_id),
            "proficiency_level": us.proficiency_level,
            "source": us.source,
            "is_verified": us.is_verified,
        })
    resumes = [
        {"id": str(r.id), "filename": r.original_filename, "uploaded_at": r.created_at.isoformat()}
        for r in db.scalars(select(Resume).where(Resume.user_id == user.id)).all()
    ]
    attempts = [
        {"id": str(a.id), "score": a.score, "passed": a.passed, "submitted_at": a.submitted_at.isoformat()}
        for a in db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.user_id == user.id)).all()
    ]
    return {
        "account": me.model_dump(mode="json"),
        "skills": skills,
        "resumes": resumes,
        "assessment_attempts": attempts,
    }


@router.delete("/me", response_model=MessageResponse)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = get_settings()
    user_upload_dir = Path(settings.upload_dir) / str(user.id)
    if user_upload_dir.exists():
        shutil.rmtree(user_upload_dir, ignore_errors=True)

    db.add(AuditLog(actor_user_id=None, action="user.delete_account", resource_type="user", resource_id=str(user.id)))
    db.delete(user)
    db.commit()
    return MessageResponse(message="Account and associated personal data permanently deleted.")
