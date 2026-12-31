from __future__ import annotations

import uuid

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.learning import LearningResource, ResourceSkill
from app.models.skill import Skill, SkillAlias, UserSkill
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.skills import (
    BulkUserSkillsRequest,
    SkillGapAnalysisResponse,
    SkillGapItem,
    SkillGraphEdge,
    SkillGraphNode,
    SkillGraphResponse,
    SkillOut,
    UserSkillOut,
)
from app.services.assessment_service import ensure_assessment_for_skill
from app.services.gap_analysis_service import analyse_user_skill_gaps
from app.services.roadmap_service import generate_roadmap_for_skills
from app.services.skill_engine import (
    build_prerequisite_graph,
    extract_skills_from_text,
    get_prerequisite_map,
    get_topological_order,
)


class CustomJobDescriptionRequest(BaseModel):
    title: str = Field(default="Target Position", max_length=200)
    description: str = Field(min_length=20, max_length=20000)

router = APIRouter(prefix="/skills", tags=["Skills & Skill Gap Analysis"])


@router.get("", response_model=list[SkillOut])
def list_skills(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Skill).where(Skill.is_active.is_(True)).order_by(Skill.name)
    if category:
        stmt = stmt.where(Skill.category.ilike(f"%{category}%"))
    skills = db.scalars(stmt).all()
    prereq_map = get_prerequisite_map(db)

    out: list[SkillOut] = []
    q_low = (q or "").lower().strip()
    for s in skills:
        aliases = [a.alias for a in db.scalars(select(SkillAlias).where(SkillAlias.skill_id == s.id)).all()]
        if q_low and q_low not in s.name.lower() and not any(q_low in a.lower() for a in aliases):
            continue
        out.append(
            SkillOut(
                id=s.id,
                slug=s.slug,
                name=s.name,
                category=s.category,
                description=s.description,
                difficulty=s.difficulty,
                estimated_hours=s.estimated_hours,
                aliases=sorted(set(aliases)),
                prerequisites=[p.name for p in prereq_map.get(s.id, [])],
            )
        )
    return out


@router.get("/my", response_model=list[UserSkillOut])
def list_my_skills(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    out: list[UserSkillOut] = []
    for us in rows:
        skill = db.get(Skill, us.skill_id)
        if not skill:
            continue
        out.append(
            UserSkillOut(
                skill_id=skill.id,
                slug=skill.slug,
                name=skill.name,
                category=skill.category,
                proficiency_level=us.proficiency_level,
                confidence_score=us.confidence_score,
                source=us.source,
                is_verified=us.is_verified,
            )
        )
    return sorted(out, key=lambda x: x.name)


@router.post("/my", response_model=list[UserSkillOut])
def upsert_my_skills(
    payload: BulkUserSkillsRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for item in payload.skills:
        skill = db.get(Skill, item.skill_id)
        if not skill:
            continue
        existing = db.scalar(
            select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill.id)
        )
        if existing:
            # Preserve assessment-verified status; only bump proficiency if higher or unverified
            if not existing.is_verified:
                existing.proficiency_level = item.proficiency_level
                existing.source = item.source
                existing.confidence_score = 0.65 if item.source == "manual" else 0.6
        else:
            db.add(
                UserSkill(
                    user_id=user.id,
                    skill_id=skill.id,
                    proficiency_level=item.proficiency_level,
                    confidence_score=0.65 if item.source == "manual" else 0.6,
                    source=item.source,
                    is_verified=False,
                )
            )
    db.commit()
    return list_my_skills(user=user, db=db)


@router.delete("/my/{skill_id}", response_model=MessageResponse)
def remove_my_skill(skill_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill_id))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not in user profile.")
    db.delete(row)
    db.commit()
    return MessageResponse(message="Skill removed from profile.")


@router.post("/analyse", response_model=SkillGapAnalysisResponse)
def run_skill_analysis(
    role_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analyse_user_skill_gaps(db, user, role_id=role_id)


@router.get("/gaps", response_model=SkillGapAnalysisResponse)
def get_skill_gaps(
    role_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analyse_user_skill_gaps(db, user, role_id=role_id)


@router.get("/recommendations", response_model=list[SkillGapItem])
def get_skill_recommendations(
    limit: int = Query(default=10, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = analyse_user_skill_gaps(db, user)
    combined = analysis.missing_skills + analysis.skills_to_improve + analysis.optional_skills
    combined.sort(key=lambda x: -x.priority_score)
    return combined[:limit]


@router.post("/analyse-description")
def analyse_custom_description(
    payload: CustomJobDescriptionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Real-time skill gap analysis against ANY user-pasted job description (no preloaded role template)."""
    extracted = extract_skills_from_text(
        db,
        f"{payload.title}\n{payload.description}",
        use_semantic_fallback=True,
    )
    user_skills = {
        us.skill_id: us
        for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    }
    matched = []
    missing = []
    for item in extracted:
        sid = item["skill_id"]
        us = user_skills.get(sid)
        entry = {
            "skill_id": str(sid),
            "slug": item["slug"],
            "name": item["name"],
            "category": item["category"],
            "matched_term": item["matched_term"],
            "confidence": item["confidence"],
            "user_proficiency": us.proficiency_level if us else 0,
            "is_verified": us.is_verified if us else False,
        }
        if us:
            matched.append(entry)
        else:
            missing.append(entry)

    # Recommend real curated resources mapped to the missing skills
    missing_ids = [item["skill_id"] for item in extracted if item["skill_id"] not in user_skills]
    resources = []
    seen_res = set()
    if missing_ids:
        for link in db.scalars(select(ResourceSkill).where(ResourceSkill.skill_id.in_(missing_ids))).all():
            if link.resource_id in seen_res:
                continue
            res = db.get(LearningResource, link.resource_id)
            if res and res.is_active:
                seen_res.add(res.id)
                resources.append({
                    "id": str(res.id),
                    "title": res.title,
                    "provider": res.provider,
                    "is_free": res.is_free,
                    "url": res.url,
                    "difficulty": res.difficulty,
                })
            if len(resources) >= 8:
                break

    total = len(extracted)
    match_pct = round((len(matched) / total) * 100.0, 1) if total > 0 else 0.0

    # Dynamically rebuild the user's personalised Roadmap & ensure Assessments exist for every missing skill!
    roadmap = generate_roadmap_for_skills(
        db=db,
        user=user,
        title=payload.title,
        missing_skill_ids=missing_ids,
    )
    generated_assessments = []
    for mid in missing_ids:
        sk = db.get(Skill, mid)
        if sk:
            ass = ensure_assessment_for_skill(db, sk)
            generated_assessments.append({"id": str(ass.id), "skill_name": sk.name, "title": ass.title})

    return {
        "title": payload.title,
        "extracted_skill_count": total,
        "match_percentage": match_pct,
        "matched_skills": matched,
        "missing_skills": missing,
        "recommended_resources": resources,
        "roadmap_updated": True,
        "roadmap_id": str(roadmap.id),
        "roadmap_title": roadmap.title,
        "assessments_ready": generated_assessments,
        "disclaimer": "Calculated live from the text you entered against your saved skill profile. Not a hiring probability.",
    }


@router.get("/graph", response_model=SkillGraphResponse)
def get_skill_graph(db: Session = Depends(get_db)):
    graph = build_prerequisite_graph(db)
    is_dag = nx.is_directed_acyclic_graph(graph)
    nodes = [
        SkillGraphNode(
            id=nid,
            slug=attrs["slug"],
            name=attrs["name"],
            category=attrs["category"],
            difficulty=attrs["difficulty"],
            estimated_hours=attrs["estimated_hours"],
        )
        for nid, attrs in graph.nodes(data=True)
    ]
    edges = [SkillGraphEdge(source=u, target=v) for u, v in graph.edges()]
    return SkillGraphResponse(
        is_dag_valid=is_dag,
        nodes=nodes,
        edges=edges,
        topological_order=get_topological_order(graph),
    )
