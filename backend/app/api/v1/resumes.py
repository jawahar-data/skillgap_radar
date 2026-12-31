from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.resume import Resume
from app.models.skill import Skill, UserSkill
from app.models.user import User, UserProfile
from app.schemas.auth import MessageResponse
from app.schemas.domain import ResumeConfirmRequest, ResumeOut
from app.services.resume_service import delete_resume_file, parse_and_store_resume

router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.post("/upload", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def upload_resume(
    file: UploadFile = File(...),
    consent: bool = Form(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    effective_consent = consent or (profile.resume_consent if profile else False)
    if effective_consent and profile and not profile.resume_consent:
        profile.resume_consent = True
        db.commit()
    resume = parse_and_store_resume(db, user, file, consent_given=effective_consent)
    return resume


@router.get("", response_model=list[ResumeOut])
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())).all()
    )


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(resume_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    return resume


@router.post("/{resume_id}/confirm", response_model=MessageResponse)
def confirm_resume_skills(
    resume_id: uuid.UUID,
    payload: ResumeConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    saved = 0
    for item in payload.skills:
        try:
            sid = uuid.UUID(str(item["skill_id"]))
            prof = max(0, min(100, int(item.get("proficiency_level", 45))))
        except (KeyError, ValueError, TypeError):
            continue
        if not db.get(Skill, sid):
            continue
        existing = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == sid))
        if existing:
            if not existing.is_verified:
                existing.proficiency_level = prof
                existing.source = "resume"
        else:
            db.add(
                UserSkill(
                    user_id=user.id,
                    skill_id=sid,
                    proficiency_level=prof,
                    confidence_score=0.65,
                    source="resume",
                    is_verified=False,
                )
            )
        saved += 1

    resume.status = "confirmed"
    db.commit()
    return MessageResponse(message=f"Saved {saved} user-confirmed skill(s) from resume.")


@router.delete("/{resume_id}", response_model=MessageResponse)
def delete_resume(resume_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    delete_resume_file(resume)
    db.delete(resume)
    db.commit()
    return MessageResponse(message="Resume and associated extracted data deleted.")
