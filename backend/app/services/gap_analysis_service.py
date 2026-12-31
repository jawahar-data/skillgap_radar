from __future__ import annotations

import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.job import JobListing, JobSkill
from app.models.skill import CareerRole, RoleSkill, Skill, UserSkill
from app.models.user import User, UserProfile
from app.schemas.skills import SkillGapAnalysisResponse, SkillGapItem
from app.services.skill_engine import build_prerequisite_graph, get_prerequisite_map


def analyse_user_skill_gaps(
    db: Session,
    user: User,
    role_id: uuid.UUID | None = None,
) -> SkillGapAnalysisResponse:
    settings = get_settings()
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    target_role_id = role_id or (profile.target_role_id if profile else None)

    if not target_role_id:
        return SkillGapAnalysisResponse(
            target_role_id=None,
            target_role_title=None,
            readiness_score=0.0,
            total_role_skills=0,
            existing_count=0,
            improve_count=0,
            missing_count=0,
            optional_count=0,
            jobs_analysed=0,
            simulated_jobs_included=0,
            existing_skills=[],
            skills_to_improve=[],
            missing_skills=[],
            optional_skills=[],
        )

    role = db.get(CareerRole, target_role_id)
    if not role:
        return SkillGapAnalysisResponse(
            target_role_id=None,
            target_role_title=None,
            readiness_score=0.0,
            total_role_skills=0,
            existing_count=0,
            improve_count=0,
            missing_count=0,
            optional_count=0,
            jobs_analysed=0,
            simulated_jobs_included=0,
            existing_skills=[],
            skills_to_improve=[],
            missing_skills=[],
            optional_skills=[],
        )

    role_skills = db.scalars(select(RoleSkill).where(RoleSkill.role_id == role.id)).all()
    user_skills_map = {
        us.skill_id: us for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    }
    prereq_map = get_prerequisite_map(db)
    graph = build_prerequisite_graph(db)

    # Calculate job-market demand across stored jobs matching target role
    role_jobs = db.scalars(
        select(JobListing).where(JobListing.classified_role_id == role.id, JobListing.is_active.is_(True))
    ).all()
    if not role_jobs:
        role_jobs = db.scalars(select(JobListing).where(JobListing.is_active.is_(True))).all()

    jobs_analysed = len(role_jobs)
    simulated_count = sum(1 for j in role_jobs if j.is_simulated)
    demand_counter: Counter[uuid.UUID] = Counter()
    if role_jobs:
        job_ids = [j.id for j in role_jobs]
        for js in db.scalars(select(JobSkill).where(JobSkill.job_id.in_(job_ids))).all():
            demand_counter[js.skill_id] += 1

    # Prerequisite importance: how many role skills depend on this skill
    role_skill_ids = {str(rs.skill_id) for rs in role_skills}
    existing_items: list[SkillGapItem] = []
    improve_items: list[SkillGapItem] = []
    missing_items: list[SkillGapItem] = []
    optional_items: list[SkillGapItem] = []

    weighted_covered = 0.0
    total_weight = 0.0

    for rs in role_skills:
        skill: Skill | None = db.get(Skill, rs.skill_id)
        if not skill:
            continue
        us = user_skills_map.get(skill.id)
        cur_prof = us.proficiency_level if us else 0
        is_verified = us.is_verified if us else False
        target_prof = rs.target_proficiency

        market_ratio = (demand_counter[skill.id] / jobs_analysed) if jobs_analysed > 0 else 0.3
        role_imp = float(rs.importance_weight)
        dependents = sum(1 for d in graph.successors(str(skill.id)) if d in role_skill_ids) if str(skill.id) in graph else 0
        prereq_imp = min(1.0, dependents / 3.0)
        gap_severity = max(0.0, (target_prof - cur_prof) / max(target_prof, 1))

        priority = (
            market_ratio * settings.gap_weight_demand
            + role_imp * settings.gap_weight_role_importance
            + prereq_imp * settings.gap_weight_prerequisite
            + gap_severity * settings.gap_weight_severity
        ) * 100.0

        # Track overall readiness score
        if rs.is_required:
            total_weight += role_imp
            weighted_covered += role_imp * min(1.0, cur_prof / max(target_prof, 1))

        prereq_names = [p.name for p in prereq_map.get(skill.id, [])]

        if not rs.is_required and cur_prof < target_prof:
            status_label = "optional"
            explanation = (
                f"{skill.name} is an optional accelerator for {role.title}, appearing in "
                f"{round(market_ratio * 100)}% of analysed listings."
            )
        elif cur_prof >= target_prof:
            status_label = "existing"
            badge = "verified via assessment" if is_verified else "self-reported or resume-derived"
            explanation = f"{skill.name} meets the target level ({cur_prof}/{target_prof}, {badge})."
        elif cur_prof > 0:
            status_label = "improve"
            explanation = (
                f"{skill.name} is currently at {cur_prof}% vs. target {target_prof}% for {role.title} "
                f"and appears in {round(market_ratio * 100)}% of analysed job listings."
            )
        else:
            status_label = "missing"
            dep_note = f" Foundational prerequisite for {dependents} other role skill(s)." if dependents else ""
            explanation = (
                f"{skill.name} is recommended because it appears in {round(market_ratio * 100)}% of relevant "
                f"{role.title} listings and is currently missing from your skill profile.{dep_note}"
            )

        item = SkillGapItem(
            skill_id=skill.id,
            slug=skill.slug,
            name=skill.name,
            category=skill.category,
            status=status_label,
            current_proficiency=cur_prof,
            target_proficiency=target_prof,
            is_verified=is_verified,
            is_required=rs.is_required,
            market_demand_pct=round(market_ratio * 100, 1),
            role_importance=round(role_imp, 2),
            prerequisite_importance=round(prereq_imp, 2),
            gap_severity=round(gap_severity, 2),
            priority_score=round(priority, 1),
            estimated_hours=skill.estimated_hours,
            difficulty=skill.difficulty,
            prerequisites=prereq_names,
            explanation=explanation,
        )
        if status_label == "existing":
            existing_items.append(item)
        elif status_label == "improve":
            improve_items.append(item)
        elif status_label == "missing":
            missing_items.append(item)
        else:
            optional_items.append(item)

    existing_items.sort(key=lambda x: -x.role_importance)
    improve_items.sort(key=lambda x: -x.priority_score)
    missing_items.sort(key=lambda x: -x.priority_score)
    optional_items.sort(key=lambda x: -x.priority_score)

    readiness = round((weighted_covered / total_weight) * 100.0, 1) if total_weight > 0 else 0.0

    return SkillGapAnalysisResponse(
        target_role_id=role.id,
        target_role_title=role.title,
        readiness_score=readiness,
        total_role_skills=len(role_skills),
        existing_count=len(existing_items),
        improve_count=len(improve_items),
        missing_count=len(missing_items),
        optional_count=len(optional_items),
        jobs_analysed=jobs_analysed,
        simulated_jobs_included=simulated_count,
        existing_skills=existing_items,
        skills_to_improve=improve_items,
        missing_skills=missing_items,
        optional_skills=optional_items,
    )
