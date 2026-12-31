from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.skill import CareerRole, RoleSkill, Skill
from app.schemas.skills import CareerRoleOut, RoleSkillOut

router = APIRouter(prefix="/careers", tags=["Careers"])


@router.get("", response_model=list[CareerRoleOut])
def list_careers(db: Session = Depends(get_db)):
    roles = db.scalars(select(CareerRole).where(CareerRole.is_active.is_(True)).order_by(CareerRole.title)).all()
    out: list[CareerRoleOut] = []
    for role in roles:
        count = len(db.scalars(select(RoleSkill.id).where(RoleSkill.role_id == role.id)).all())
        out.append(
            CareerRoleOut(
                id=role.id,
                slug=role.slug,
                title=role.title,
                category=role.category,
                description=role.description,
                skill_count=count,
            )
        )
    return out


@router.get("/{career_id}", response_model=CareerRoleOut)
def get_career(career_id: uuid.UUID, db: Session = Depends(get_db)):
    role = db.get(CareerRole, career_id)
    if not role or not role.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Career role not found.")
    count = len(db.scalars(select(RoleSkill.id).where(RoleSkill.role_id == role.id)).all())
    return CareerRoleOut(
        id=role.id,
        slug=role.slug,
        title=role.title,
        category=role.category,
        description=role.description,
        skill_count=count,
    )


@router.get("/{career_id}/skills", response_model=list[RoleSkillOut])
def get_career_skills(career_id: uuid.UUID, db: Session = Depends(get_db)):
    role = db.get(CareerRole, career_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Career role not found.")
    rows = db.scalars(
        select(RoleSkill).where(RoleSkill.role_id == career_id).order_by(RoleSkill.importance_weight.desc())
    ).all()
    out: list[RoleSkillOut] = []
    for rs in rows:
        skill = db.get(Skill, rs.skill_id)
        if not skill:
            continue
        out.append(
            RoleSkillOut(
                skill_id=skill.id,
                slug=skill.slug,
                name=skill.name,
                category=skill.category,
                difficulty=skill.difficulty,
                estimated_hours=skill.estimated_hours,
                importance_weight=rs.importance_weight,
                is_required=rs.is_required,
                target_proficiency=rs.target_proficiency,
            )
        )
    return out
