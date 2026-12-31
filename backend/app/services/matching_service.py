from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.job import JobListing, JobMatch, JobSkill
from app.models.skill import Skill, UserSkill
from app.models.user import User, UserProfile
from app.services.skill_engine import compute_semantic_similarity

EXP_RANK = {"student": 0, "intern": 0, "entry": 1, "mid": 2, "senior": 3}


def calculate_job_match(
    db: Session,
    user: User,
    job: JobListing,
    override_skill_ids: set[uuid.UUID] | None = None,
    persist: bool = True,
) -> dict:
    settings = get_settings()
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    user_skills = db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    user_skill_ids = {us.skill_id for us in user_skills}
    if override_skill_ids is not None:
        user_skill_ids = override_skill_ids

    skills_by_id = {s.id: s for s in db.scalars(select(Skill)).all()}
    job_skills = db.scalars(select(JobSkill).where(JobSkill.job_id == job.id)).all()

    req_ids = [js.skill_id for js in job_skills if js.is_required]
    pref_ids = [js.skill_id for js in job_skills if not js.is_required]

    matched_req = [sid for sid in req_ids if sid in user_skill_ids]
    missing_req = [sid for sid in req_ids if sid not in user_skill_ids]
    matched_pref = [sid for sid in pref_ids if sid in user_skill_ids]
    missing_pref = [sid for sid in pref_ids if sid not in user_skill_ids]

    req_cov = (len(matched_req) / len(req_ids)) if req_ids else 0.5
    pref_cov = (len(matched_pref) / len(pref_ids)) if pref_ids else 0.5

    user_exp = EXP_RANK.get((profile.experience_level if profile else "student").lower(), 0)
    job_exp = EXP_RANK.get((job.experience_level or "entry").lower(), 1)
    diff = abs(user_exp - job_exp)
    if user_exp >= job_exp:
        exp_score = 1.0
    elif diff == 1:
        exp_score = 0.7
    elif diff == 2:
        exp_score = 0.4
    else:
        exp_score = 0.2

    user_text = " ".join(skills_by_id[sid].name for sid in user_skill_ids if sid in skills_by_id)
    if profile and profile.education:
        user_text += f" {profile.education}"
    job_text = f"{job.title} {job.description}"
    semantic_score = compute_semantic_similarity(user_text, job_text)

    total_w = (
        settings.match_weight_required
        + settings.match_weight_preferred
        + settings.match_weight_experience
        + settings.match_weight_semantic
    ) or 1.0

    score = (
        (
            req_cov * settings.match_weight_required
            + pref_cov * settings.match_weight_preferred
            + exp_score * settings.match_weight_experience
            + semantic_score * settings.match_weight_semantic
        )
        / total_w
    ) * 100.0
    score = round(min(100.0, max(0.0, score)), 1)

    matched_names = sorted(skills_by_id[s].name for s in set(matched_req + matched_pref) if s in skills_by_id)
    missing_req_names = sorted(skills_by_id[s].name for s in missing_req if s in skills_by_id)
    missing_pref_names = sorted(skills_by_id[s].name for s in missing_pref if s in skills_by_id)

    explanation = (
        f"You match {len(matched_req)}/{len(req_ids)} required skills "
        f"and {len(matched_pref)}/{len(pref_ids)} preferred skills for this role."
    )
    if missing_req_names:
        explanation += f" Focus next on: {', '.join(missing_req_names[:4])}."
    if job.is_simulated:
        explanation += " (Simulated demo listing for offline testing.)"

    if persist:
        existing = db.scalar(
            select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job.id)
        )
        if existing:
            existing.match_score = score
            existing.required_coverage = round(req_cov * 100, 1)
            existing.preferred_coverage = round(pref_cov * 100, 1)
            existing.experience_score = round(exp_score * 100, 1)
            existing.semantic_score = round(semantic_score * 100, 1)
            existing.explanation = explanation
            existing.matched_skills = matched_names
            existing.missing_required = missing_req_names
            existing.missing_preferred = missing_pref_names
        else:
            db.add(
                JobMatch(
                    user_id=user.id,
                    job_id=job.id,
                    match_score=score,
                    required_coverage=round(req_cov * 100, 1),
                    preferred_coverage=round(pref_cov * 100, 1),
                    experience_score=round(exp_score * 100, 1),
                    semantic_score=round(semantic_score * 100, 1),
                    explanation=explanation,
                    matched_skills=matched_names,
                    missing_required=missing_req_names,
                    missing_preferred=missing_pref_names,
                )
            )
        db.commit()

    return {
        "job_id": job.id,
        "job_title": job.title,
        "company": job.company,
        "source_platform": job.source_platform,
        "is_simulated": job.is_simulated,
        "application_url": job.application_url,
        "match_score": score,
        "required_coverage": round(req_cov * 100, 1),
        "preferred_coverage": round(pref_cov * 100, 1),
        "experience_score": round(exp_score * 100, 1),
        "semantic_score": round(semantic_score * 100, 1),
        "matched_skills": matched_names,
        "missing_required": missing_req_names,
        "missing_preferred": missing_pref_names,
        "explanation": explanation,
    }
