from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.learning import LearningPath, LearningPhase, LearningResource, LearningTask, ResourceSkill
from app.models.skill import Skill, UserSkill
from app.models.user import User, UserProfile
from app.schemas.domain import LearningResourceOut
from app.services.gap_analysis_service import analyse_user_skill_gaps

LEVEL_MAP = {"beginner": 0, "intermediate": 1, "advanced": 2}
EXP_TO_LEVEL = {"student": 0, "intern": 0, "entry": 0, "mid": 1, "senior": 2}


def rank_learning_resources(
    db: Session,
    user: User,
    skill_id: uuid.UUID | None = None,
    free_only: bool | None = None,
    difficulty: str | None = None,
    language: str | None = None,
    max_budget: float | None = None,
    max_duration: float | None = None,
    provider: str | None = None,
    certificate_only: bool = False,
    resource_type: str | None = None,
    limit: int = 30,
) -> list[LearningResourceOut]:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    user_skills = {us.skill_id: us for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()}
    skills_by_id = {s.id: s for s in db.scalars(select(Skill)).all()}

    # Prioritise skills from the user's latest active roadmap (e.g. from pasted JD!), falling back to gap analysis
    priority_skills: dict[uuid.UUID, float] = {}
    active_path = db.scalar(
        select(LearningPath)
        .where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))
        .order_by(LearningPath.created_at.desc())
    )
    if active_path:
        phase_ids = list(db.scalars(select(LearningPhase.id).where(LearningPhase.learning_path_id == active_path.id)).all())
        if phase_ids:
            for t in db.scalars(select(LearningTask).where(LearningTask.phase_id.in_(phase_ids))).all():
                if t.skill_id and t.status not in ("verified",):
                    priority_skills[t.skill_id] = 1.0
    if not priority_skills:
        gap = analyse_user_skill_gaps(db, user)
        for item in gap.missing_skills + gap.skills_to_improve + gap.optional_skills:
            priority_skills[item.skill_id] = item.priority_score / 100.0
    if skill_id:
        priority_skills = {skill_id: 1.0}

    resources = db.scalars(select(LearningResource).where(LearningResource.is_active.is_(True))).all()
    budget = max_budget if max_budget is not None else (profile.learning_budget if profile else None)
    pref_lang = (language or (profile.learning_language if profile else "English")).lower()
    target_lvl = EXP_TO_LEVEL.get((profile.experience_level if profile else "student").lower(), 0)

    ranked: list[LearningResourceOut] = []
    now = datetime.now(timezone.utc)

    for res in resources:
        if free_only is True and not res.is_free:
            continue
        if free_only is False and res.is_free:
            continue
        if difficulty and res.difficulty.lower() != difficulty.lower():
            continue
        if language and res.language.lower() != language.lower():
            continue
        if max_budget is not None and not res.is_free and (res.price or 0.0) > max_budget:
            continue
        if max_duration is not None and res.duration_hours is not None and res.duration_hours > max_duration:
            continue
        if provider and provider.lower() not in res.provider.lower():
            continue
        if certificate_only and not res.has_certificate:
            continue
        if resource_type and res.resource_type.lower() != resource_type.lower():
            continue

        rs_links = db.scalars(select(ResourceSkill).where(ResourceSkill.resource_id == res.id)).all()
        res_skill_ids = [r.skill_id for r in rs_links]
        if skill_id and skill_id not in res_skill_ids:
            continue

        # 1. Skill relevance (0.35)
        if res_skill_ids:
            rel_scores = [priority_skills.get(sid, 0.15 if sid not in user_skills else 0.05) for sid in res_skill_ids]
            skill_rel = min(1.0, max(rel_scores))
        else:
            skill_rel = 0.1

        # 2. Level compatibility (0.20)
        res_lvl = LEVEL_MAP.get(res.difficulty.lower(), 1)
        lvl_compat = max(0.2, 1.0 - abs(res_lvl - target_lvl) * 0.35)

        # 3. User preference match (0.15)
        pref_match = 1.0 if res.language.lower() == pref_lang else 0.4

        # 4. Resource quality (0.15) — never falsely inflate missing ratings
        if res.rating is not None:
            quality = min(1.0, max(0.0, res.rating / 5.0))
        else:
            quality = 0.65 if res.provider.lower() == "official docs" else 0.5

        # 5. Freshness (0.10)
        if res.published_at:
            pub = res.published_at if res.published_at.tzinfo else res.published_at.replace(tzinfo=timezone.utc)
            age_days = max(0, (now - pub).days)
            freshness = max(0.2, 1.0 - age_days / 730.0)
        else:
            freshness = 0.6

        # 6. Budget compatibility (0.05)
        if res.is_free:
            budget_score = 1.0
        elif budget is not None and res.price is not None:
            budget_score = 1.0 if res.price <= budget else max(0.1, 1.0 - (res.price - budget) / max(res.price, 1.0))
        else:
            budget_score = 0.5

        total_score = (
            skill_rel * 0.35
            + lvl_compat * 0.20
            + pref_match * 0.15
            + quality * 0.15
            + freshness * 0.10
            + budget_score * 0.05
        ) * 100.0

        notes = []
        if res.rating is None:
            notes.append("Rating unavailable")
        if not res.is_free and res.price is None:
            notes.append("Price unavailable")

        ranked.append(
            LearningResourceOut(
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
                skills=[skills_by_id[s].name for s in res_skill_ids if s in skills_by_id],
                recommendation_score=round(total_score, 1),
                availability_note="; ".join(notes) if notes else None,
                published_at=res.published_at,
            )
        )

    ranked.sort(key=lambda x: -(x.recommendation_score or 0.0))
    return ranked[:limit]
