from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_admin
from app.models import (
    ApiSyncLog,
    Assessment,
    AssessmentAttempt,
    AuditLog,
    CareerRole,
    JobListing,
    LearningResource,
    Question,
    ResourceSkill,
    RoleSkill,
    Skill,
    SkillAlias,
    SkillDependency,
    Subscription,
    SubscriptionPlan,
    User,
)
from app.providers.job_providers.base import NormalizedJob
from app.services.job_service import ingest_normalized_jobs
from app.services.skill_engine import build_prerequisite_graph, normalize_term, validate_no_cycle

router = APIRouter(prefix="/admin", tags=["Administration"], dependencies=[Depends(require_admin)])


class AdminCareerCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=2, max_length=120)
    category: str = "Engineering"
    description: str = ""


class AdminSkillCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=1, max_length=120)
    category: str
    description: str = ""
    difficulty: str = "intermediate"
    estimated_hours: int = 20
    aliases: list[str] = Field(default_factory=list)


class AdminDependencyCreate(BaseModel):
    skill_id: uuid.UUID
    prerequisite_id: uuid.UUID


class AdminJobImport(BaseModel):
    jobs: list[dict]


class AdminResourceCreate(BaseModel):
    title: str
    provider: str
    resource_type: str = "free_course"
    url: str
    description: str = ""
    difficulty: str = "beginner"
    duration_hours: float | None = None
    language: str = "English"
    is_free: bool = True
    price: float | None = None
    skill_ids: list[uuid.UUID] = Field(default_factory=list)


class AdminQuestionCreate(BaseModel):
    assessment_id: uuid.UUID
    question_type: str = "mcq"
    prompt: str
    options: list[str]
    correct_answer: str
    explanation: str = ""
    difficulty: str = "intermediate"


class AdminPlanUpdate(BaseModel):
    price: float | None = Field(default=None, ge=0)
    name: str | None = None
    features: list[str] | None = None
    is_active: bool | None = None


@router.get("/analytics")
def platform_analytics(db: Session = Depends(get_db)):
    return {
        "total_users": db.scalar(select(func.count(User.id))) or 0,
        "total_careers": db.scalar(select(func.count(CareerRole.id))) or 0,
        "total_skills": db.scalar(select(func.count(Skill.id))) or 0,
        "total_jobs": db.scalar(select(func.count(JobListing.id))) or 0,
        "real_jobs": db.scalar(select(func.count(JobListing.id)).where(JobListing.is_simulated.is_(False))) or 0,
        "simulated_jobs": db.scalar(select(func.count(JobListing.id)).where(JobListing.is_simulated.is_(True))) or 0,
        "total_resources": db.scalar(select(func.count(LearningResource.id))) or 0,
        "total_assessment_attempts": db.scalar(select(func.count(AssessmentAttempt.id))) or 0,
        "active_subscriptions": db.scalar(select(func.count(Subscription.id)).where(Subscription.status == "active")) or 0,
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    users = db.scalars(select(User).order_by(User.created_at.desc()).limit(100)).all()
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_verified": u.is_verified,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.post("/careers", status_code=status.HTTP_201_CREATED)
def create_career(payload: AdminCareerCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(CareerRole).where(CareerRole.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Career role slug already exists.")
    role = CareerRole(**payload.model_dump())
    db.add(role)
    db.add(AuditLog(actor_user_id=admin.id, action="admin.create_career", resource_type="career_role", resource_id=payload.slug))
    db.commit()
    db.refresh(role)
    return {"id": str(role.id), "slug": role.slug, "title": role.title}


@router.post("/skills", status_code=status.HTTP_201_CREATED)
def create_skill(payload: AdminSkillCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(Skill).where(Skill.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Skill slug already exists.")
    skill = Skill(
        slug=payload.slug,
        name=payload.name,
        category=payload.category,
        description=payload.description,
        difficulty=payload.difficulty,
        estimated_hours=payload.estimated_hours,
    )
    db.add(skill)
    db.flush()
    for raw in [payload.name] + payload.aliases:
        norm = normalize_term(raw)
        if norm and not db.scalar(select(SkillAlias).where(SkillAlias.alias_normalized == norm)):
            db.add(SkillAlias(skill_id=skill.id, alias=raw, alias_normalized=norm))
    db.add(AuditLog(actor_user_id=admin.id, action="admin.create_skill", resource_type="skill", resource_id=payload.slug))
    db.commit()
    db.refresh(skill)
    return {"id": str(skill.id), "slug": skill.slug, "name": skill.name}


@router.post("/skills/dependencies", status_code=status.HTTP_201_CREATED)
def add_skill_dependency(payload: AdminDependencyCreate, db: Session = Depends(get_db)):
    if not db.get(Skill, payload.skill_id) or not db.get(Skill, payload.prerequisite_id):
        raise HTTPException(status_code=404, detail="Skill or prerequisite not found.")
    graph = build_prerequisite_graph(db)
    if not validate_no_cycle(graph, payload.prerequisite_id, payload.skill_id):
        raise HTTPException(status_code=400, detail="Adding this dependency would create a circular prerequisite cycle.")
    exists = db.scalar(
        select(SkillDependency).where(
            SkillDependency.skill_id == payload.skill_id,
            SkillDependency.prerequisite_id == payload.prerequisite_id,
        )
    )
    if exists:
        return {"message": "Dependency already exists."}
    db.add(SkillDependency(skill_id=payload.skill_id, prerequisite_id=payload.prerequisite_id))
    db.commit()
    return {"message": "Prerequisite edge added and DAG acyclicity verified."}


@router.post("/jobs/import")
def import_jobs(payload: AdminJobImport, db: Session = Depends(get_db)):
    normalized = [
        NormalizedJob(
            source_platform=str(j.get("source_platform", "admin_import")),
            title=str(j["title"]),
            company=str(j["company"]),
            description=str(j.get("description", "")),
            location=str(j.get("location", "Remote")),
            application_url=str(j["application_url"]),
            is_remote=bool(j.get("is_remote", False)),
            employment_type=str(j.get("employment_type", "full_time")),
            experience_level=str(j.get("experience_level", "entry")),
            is_simulated=bool(j.get("is_simulated", False)),
        )
        for j in payload.jobs
        if j.get("title") and j.get("company") and j.get("application_url")
    ]
    inserted, deduped = ingest_normalized_jobs(db, normalized)
    return {"inserted": inserted, "deduped": deduped}


@router.post("/resources", status_code=status.HTTP_201_CREATED)
def add_resource(payload: AdminResourceCreate, db: Session = Depends(get_db)):
    if db.scalar(select(LearningResource).where(LearningResource.url == payload.url)):
        raise HTTPException(status_code=409, detail="Resource URL already exists.")
    res = LearningResource(
        title=payload.title,
        provider=payload.provider,
        resource_type=payload.resource_type,
        url=payload.url,
        description=payload.description,
        difficulty=payload.difficulty,
        duration_hours=payload.duration_hours,
        language=payload.language,
        is_free=payload.is_free,
        price=payload.price,
    )
    db.add(res)
    db.flush()
    for sid in payload.skill_ids:
        if db.get(Skill, sid):
            db.add(ResourceSkill(resource_id=res.id, skill_id=sid))
    db.commit()
    return {"id": str(res.id), "title": res.title}


@router.patch("/resources/{resource_id}/toggle")
def toggle_resource(resource_id: uuid.UUID, db: Session = Depends(get_db)):
    res = db.get(LearningResource, resource_id)
    if not res:
        raise HTTPException(status_code=404, detail="Resource not found.")
    res.is_active = not res.is_active
    db.commit()
    return {"id": str(res.id), "is_active": res.is_active}


@router.post("/assessments/questions", status_code=status.HTTP_201_CREATED)
def add_question(payload: AdminQuestionCreate, db: Session = Depends(get_db)):
    a = db.get(Assessment, payload.assessment_id)
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    q = Question(
        assessment_id=a.id,
        skill_id=a.skill_id,
        question_type=payload.question_type,
        prompt=payload.prompt,
        options=payload.options,
        correct_answer=payload.correct_answer,
        explanation=payload.explanation,
        difficulty=payload.difficulty,
    )
    db.add(q)
    db.commit()
    return {"id": str(q.id), "assessment_id": str(a.id)}


@router.get("/sync-logs")
def get_sync_logs(db: Session = Depends(get_db)):
    logs = db.scalars(select(ApiSyncLog).order_by(ApiSyncLog.started_at.desc()).limit(50)).all()
    return [
        {
            "id": str(l.id),
            "provider": l.provider,
            "status": l.status,
            "fetched": l.records_fetched,
            "inserted": l.records_inserted,
            "deduped": l.records_deduped,
            "error_message": l.error_message,
            "started_at": l.started_at.isoformat(),
        }
        for l in logs
    ]


@router.patch("/plans/{plan_code}")
def update_plan(plan_code: str, payload: AdminPlanUpdate, db: Session = Depends(get_db)):
    plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == plan_code))
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(plan, k, v)
    db.commit()
    return {"code": plan.code, "price": plan.price, "is_active": plan.is_active}
