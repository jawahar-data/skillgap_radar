from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import JobListing
from app.models.learning import LearningResource, ResourceSkill
from app.models.skill import RoleSkill, Skill, UserSkill
from app.models.user import User, UserProfile
from app.schemas.domain import SimulatorResponse, SimulatorStepOut
from app.services.matching_service import calculate_job_match


def simulate_skills_impact(
    db: Session,
    user: User,
    hypothetical_skill_ids: list[uuid.UUID],
    match_threshold: float = 65.0,
) -> SimulatorResponse:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    current_ids = {
        us.skill_id for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    }
    skills_by_id = {s.id: s for s in db.scalars(select(Skill)).all()}

    jobs_query = select(JobListing).where(JobListing.is_active.is_(True))
    if profile and profile.target_role_id:
        role_jobs = db.scalars(jobs_query.where(JobListing.classified_role_id == profile.target_role_id)).all()
        jobs = role_jobs if role_jobs else db.scalars(jobs_query).all()
    else:
        jobs = db.scalars(jobs_query).all()

    def _evaluate(skill_set: set[uuid.UUID]) -> tuple[float, int]:
        if not jobs:
            return 0.0, 0
        scores = [
            calculate_job_match(db, user, job, override_skill_ids=skill_set, persist=False)["match_score"]
            for job in jobs
        ]
        avg_score = round(sum(scores) / len(scores), 1)
        matching = sum(1 for sc in scores if sc >= match_threshold)
        return avg_score, matching

    base_avg, base_matching = _evaluate(current_ids)
    running_ids = set(current_ids)
    running_avg = base_avg
    total_hours = 0
    total_min_cost = 0.0
    steps: list[SimulatorStepOut] = []

    for sid in hypothetical_skill_ids:
        skill = skills_by_id.get(sid)
        if not skill or sid in running_ids:
            continue
        running_ids.add(sid)
        new_avg, _ = _evaluate(running_ids)

        # Estimate cheapest learning resource cost (0 if free course exists)
        rs_links = db.scalars(select(ResourceSkill).where(ResourceSkill.skill_id == sid)).all()
        min_cost = 0.0
        if rs_links:
            prices = []
            for rl in rs_links:
                res = db.get(LearningResource, rl.resource_id)
                if res and res.is_active:
                    prices.append(0.0 if res.is_free else float(res.price or 0.0))
            if prices:
                min_cost = min(prices)

        total_hours += skill.estimated_hours
        total_min_cost += min_cost
        steps.append(
            SimulatorStepOut(
                skill_id=sid,
                skill_name=skill.name,
                projected_match_score=new_avg,
                incremental_gain=round(new_avg - running_avg, 1),
                estimated_hours=skill.estimated_hours,
                estimated_min_cost_inr=min_cost,
            )
        )
        running_avg = new_avg

    final_avg, final_matching = _evaluate(running_ids)

    remaining_gaps: list[str] = []
    if profile and profile.target_role_id:
        for rs in db.scalars(select(RoleSkill).where(RoleSkill.role_id == profile.target_role_id, RoleSkill.is_required.is_(True))).all():
            if rs.skill_id not in running_ids and rs.skill_id in skills_by_id:
                remaining_gaps.append(skills_by_id[rs.skill_id].name)

    return SimulatorResponse(
        current_match_score=base_avg,
        projected_match_score=final_avg,
        current_matching_jobs=base_matching,
        projected_matching_jobs=final_matching,
        additional_matching_jobs=max(0, final_matching - base_matching),
        total_estimated_hours=total_hours,
        estimated_total_min_cost_inr=round(total_min_cost, 2),
        suggested_learning_order=[s.skill_name for s in steps],
        remaining_skill_gaps=sorted(remaining_gaps),
        step_by_step=steps,
    )
