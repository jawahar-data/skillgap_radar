from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_premium
from app.models.assessment import Assessment, AssessmentAttempt, Question
from app.models.learning import LearningPath, LearningPhase, LearningTask
from app.models.skill import Skill
from app.models.user import User
from app.schemas.domain import (
    AssessmentDetailOut,
    AssessmentResultOut,
    AssessmentSubmitRequest,
    AssessmentSummaryOut,
    QuestionOut,
)
from app.services.assessment_service import ensure_assessment_for_skill, submit_assessment

router = APIRouter(prefix="/assessments", tags=["Assessments"])


@router.get("", response_model=list[AssessmentSummaryOut])
def list_assessments(
    skill_id: uuid.UUID | None = None,
    active_only: bool = False,
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    # Ensure assessments exist and float to the top for every skill in the user's active roadmap!
    priority_skill_ids: set[uuid.UUID] = set()
    active_path = db.scalar(
        select(LearningPath)
        .where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))
        .order_by(LearningPath.created_at.desc())
    )
    if active_path:
        phase_ids = list(db.scalars(select(LearningPhase.id).where(LearningPhase.learning_path_id == active_path.id)).all())
        if phase_ids:
            for t in db.scalars(select(LearningTask).where(LearningTask.phase_id.in_(phase_ids))).all():
                if t.skill_id:
                    priority_skill_ids.add(t.skill_id)
                    sk = db.get(Skill, t.skill_id)
                    if sk:
                        ensure_assessment_for_skill(db, sk)

    if active_only and not priority_skill_ids:
        return []

    stmt = select(Assessment).where(Assessment.is_active.is_(True))
    if skill_id:
        stmt = stmt.where(Assessment.skill_id == skill_id)
    elif active_only:
        stmt = stmt.where(Assessment.skill_id.in_(list(priority_skill_ids)))
    out: list[AssessmentSummaryOut] = []
    for a in db.scalars(stmt).all():
        skill = db.get(Skill, a.skill_id)
        qcount = len(db.scalars(select(Question.id).where(Question.assessment_id == a.id, Question.is_active.is_(True))).all())
        out.append(
            AssessmentSummaryOut(
                id=a.id,
                skill_id=a.skill_id,
                skill_name=skill.name if skill else "Unknown",
                title=a.title,
                description=a.description,
                difficulty=a.difficulty,
                passing_score=a.passing_score,
                question_count=qcount,
            )
        )
    out.sort(key=lambda x: (0 if x.skill_id in priority_skill_ids else 1, x.skill_name))
    return out


@router.get("/history")
def assessment_history(
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    attempts = db.scalars(
        select(AssessmentAttempt)
        .where(AssessmentAttempt.user_id == user.id)
        .order_by(AssessmentAttempt.submitted_at.desc())
    ).all()
    out = []
    for att in attempts:
        a = db.get(Assessment, att.assessment_id)
        sk = db.get(Skill, a.skill_id) if a else None
        out.append({
            "attempt_id": str(att.id),
            "assessment_id": str(att.assessment_id),
            "assessment_title": a.title if a else "Assessment",
            "skill_name": sk.name if sk else "Skill",
            "score": att.score,
            "passed": att.passed,
            "weak_areas": att.weak_areas,
            "recommended_revision": att.recommended_revision,
            "submitted_at": att.submitted_at.isoformat(),
        })
    return out


@router.get("/{assessment_id}", response_model=AssessmentDetailOut)
def get_assessment(
    assessment_id: uuid.UUID,
    _user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    a = db.get(Assessment, assessment_id)
    if not a or not a.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    skill = db.get(Skill, a.skill_id)
    questions = db.scalars(
        select(Question).where(Question.assessment_id == a.id, Question.is_active.is_(True))
    ).all()
    return AssessmentDetailOut(
        id=a.id,
        skill_id=a.skill_id,
        skill_name=skill.name if skill else "Unknown",
        title=a.title,
        description=a.description,
        difficulty=a.difficulty,
        passing_score=a.passing_score,
        question_count=len(questions),
        questions=[
            QuestionOut(
                id=q.id,
                question_type=q.question_type,
                prompt=q.prompt,
                options=q.options,
                difficulty=q.difficulty,
            )
            for q in questions
        ],
    )


@router.post("/{assessment_id}/submit", response_model=AssessmentResultOut)
def submit_assessment_attempt(
    assessment_id: uuid.UUID,
    payload: AssessmentSubmitRequest,
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    a = db.get(Assessment, assessment_id)
    if not a or not a.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    return submit_assessment(db, user, a, payload.answers)
