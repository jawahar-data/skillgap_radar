from __future__ import annotations

import math
import uuid
from datetime import date, datetime, timezone

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.learning import (
    LearningPath,
    LearningPhase,
    LearningResource,
    LearningTask,
    ResourceSkill,
    UserProgress,
)
from app.models.skill import CareerRole, Skill, UserSkill
from app.models.user import User, UserProfile
from app.schemas.domain import RoadmapPhaseOut, RoadmapResponse, RoadmapTaskOut
from app.services.gap_analysis_service import analyse_user_skill_gaps
from app.services.skill_engine import build_prerequisite_graph, get_prerequisite_map

CATEGORY_PHASE_TITLES = [
    ("Foundations", {"Programming", "Databases", "Developer Tools", "Systems", "Mathematics", "Analytics", "Computer Science"}),
    ("Core Domain Skills", {"Data Processing", "Data Engineering", "Backend", "BI & Visualization", "Quality"}),
    ("Scalability & Distributed Systems", {"Big Data", "Orchestration", "Streaming", "Architecture"}),
    ("Machine Learning & AI", {"Machine Learning", "AI & ML"}),
    ("Cloud & Deployment", {"Cloud", "DevOps"}),
]


def _phase_bucket(category: str) -> tuple[int, str]:
    for idx, (label, cats) in enumerate(CATEGORY_PHASE_TITLES, start=1):
        if category in cats:
            return idx, label
    return 6, "Specialisation & Mastery"


def generate_learning_roadmap(
    db: Session,
    user: User,
    target_role_id: uuid.UUID | None = None,
    weekly_hours: int | None = None,
    target_date: date | None = None,
    include_optional: bool = False,
) -> RoadmapResponse:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    role_id = target_role_id or (profile.target_role_id if profile else None)
    hours_per_week = max(1, weekly_hours or (profile.weekly_hours if profile else 10))
    goal_date = target_date or (profile.target_date if profile else None)

    gap = analyse_user_skill_gaps(db, user, role_id=role_id)
    role = db.get(CareerRole, role_id) if role_id else None

    candidates = list(gap.missing_skills) + list(gap.skills_to_improve)
    if include_optional:
        candidates += list(gap.optional_skills)

    # Order candidates using topological prerequisite order from NetworkX DAG
    graph = build_prerequisite_graph(db)
    candidate_ids = {str(c.skill_id) for c in candidates}
    candidate_map = {str(c.skill_id): c for c in candidates}
    prereq_map = get_prerequisite_map(db)

    sub = graph.subgraph([n for n in graph.nodes() if n in candidate_ids])
    ordered_ids = list(nx.topological_sort(sub)) if nx.is_directed_acyclic_graph(sub) else list(candidate_ids)
    # Include any candidate missing from graph
    for cid in candidate_ids:
        if cid not in ordered_ids:
            ordered_ids.append(cid)

    # Deactivate previous active paths
    for old in db.scalars(select(LearningPath).where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))).all():
        old.is_active = False

    total_hours = sum(
        max(2, round(candidate_map[cid].estimated_hours * max(0.35, candidate_map[cid].gap_severity)))
        for cid in ordered_ids
    )
    est_weeks = max(1, math.ceil(total_hours / hours_per_week)) if total_hours > 0 else 1

    path = LearningPath(
        user_id=user.id,
        target_role_id=role.id if role else None,
        title=f"{role.title if role else 'Career'} Adaptive Roadmap",
        total_estimated_hours=total_hours,
        weekly_hours=hours_per_week,
        estimated_weeks=est_weeks,
        target_date=goal_date,
        is_active=True,
    )
    db.add(path)
    db.flush()

    # Group ordered skills by learning phase while respecting order
    phase_buckets: dict[int, tuple[str, list]] = {}
    for cid in ordered_ids:
        item = candidate_map[cid]
        bucket_idx, bucket_title = _phase_bucket(item.category)
        phase_buckets.setdefault(bucket_idx, (bucket_title, []))[1].append(item)

    current_week = 1
    week_acc = 0.0
    order_counter = 0

    for phase_num, idx in enumerate(sorted(phase_buckets.keys()), start=1):
        title, items = phase_buckets[idx]
        phase = LearningPhase(
            learning_path_id=path.id,
            phase_number=phase_num,
            title=f"Phase {phase_num}: {title}",
            description=f"Build mastery in {', '.join(i.name for i in items[:5])}.",
        )
        db.add(phase)
        db.flush()

        for item in items:
            skill_hours = float(max(2, round(item.estimated_hours * max(0.35, item.gap_severity))))
            if week_acc + skill_hours > hours_per_week and week_acc > 0:
                current_week += 1
                week_acc = 0.0
            week_acc += skill_hours
            order_counter += 1

            # Attach matching curated resources
            res_links = db.scalars(select(ResourceSkill).where(ResourceSkill.skill_id == item.skill_id)).all()
            res_ids = [str(r.resource_id) for r in res_links[:4]]

            prereq_ids = [str(p.id) for p in prereq_map.get(item.skill_id, [])]
            task = LearningTask(
                phase_id=phase.id,
                skill_id=item.skill_id,
                week_number=current_week,
                order_index=order_counter,
                title=f"Master {item.name}" if item.status == "missing" else f"Strengthen {item.name} ({item.current_proficiency}% → {item.target_proficiency}%)",
                description=item.explanation,
                estimated_hours=skill_hours,
                practical_exercise=f"Build a small hands-on mini-project applying {item.name} to a realistic {role.title if role else 'industry'} scenario and push it to Git.",
                recommended_resource_ids=res_ids,
                prerequisite_skill_ids=prereq_ids,
                requires_assessment=True,
                status="not_started",
            )
            db.add(task)

    # Add Capstone & Interview Preparation phase
    capstone_phase = LearningPhase(
        learning_path_id=path.id,
        phase_number=len(phase_buckets) + 1,
        title=f"Phase {len(phase_buckets) + 1}: Capstone & Interview Prep",
        description="Synthesise your new skills in an end-to-end portfolio project and prepare for technical interviews.",
    )
    db.add(capstone_phase)
    db.flush()
    db.add(
        LearningTask(
            phase_id=capstone_phase.id,
            skill_id=None,
            week_number=current_week + 1,
            order_index=order_counter + 1,
            title=f"End-to-End {role.title if role else 'Career'} Capstone Project",
            description="Combine your acquired skills into a documented portfolio project and refresh your resume.",
            estimated_hours=12.0,
            practical_exercise="Deploy your project, add architecture diagrams & README, and run mock technical questions.",
            recommended_resource_ids=[],
            prerequisite_skill_ids=[],
            requires_assessment=False,
            status="not_started",
        )
    )

    path.estimated_weeks = current_week + 1
    db.commit()
    return serialize_roadmap(db, user, path)


def serialize_roadmap(db: Session, user: User, path: LearningPath) -> RoadmapResponse:
    user_skills = {
        str(us.skill_id): us for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    }
    skills_by_id = {s.id: s for s in db.scalars(select(Skill)).all()}
    progress_by_task = {
        up.task_id: up for up in db.scalars(select(UserProgress).where(UserProgress.user_id == user.id)).all()
    }

    phases_out: list[RoadmapPhaseOut] = []
    total_tasks = 0
    done_tasks = 0
    hours_logged = 0.0

    for phase in db.scalars(
        select(LearningPhase).where(LearningPhase.learning_path_id == path.id).order_by(LearningPhase.phase_number)
    ).all():
        tasks_out: list[RoadmapTaskOut] = []
        for task in db.scalars(
            select(LearningTask).where(LearningTask.phase_id == phase.id).order_by(LearningTask.order_index)
        ).all():
            total_tasks += 1
            if task.status in ("completed", "verified"):
                done_tasks += 1
            up = progress_by_task.get(task.id)
            spent = up.hours_spent if up else 0.0
            hours_logged += spent

            # Unlocked if all prerequisites exist in user_skills with proficiency >= 40 or no prereqs in roadmap
            prereq_met = all(
                (pid in user_skills and user_skills[pid].proficiency_level >= 40)
                for pid in (task.prerequisite_skill_ids or [])
            ) if task.prerequisite_skill_ids else True

            skill = skills_by_id.get(task.skill_id) if task.skill_id else None
            tasks_out.append(
                RoadmapTaskOut(
                    id=task.id,
                    phase_id=phase.id,
                    skill_id=task.skill_id,
                    skill_name=skill.name if skill else None,
                    week_number=task.week_number,
                    order_index=task.order_index,
                    title=task.title,
                    description=task.description,
                    estimated_hours=task.estimated_hours,
                    practical_exercise=task.practical_exercise,
                    recommended_resource_ids=task.recommended_resource_ids or [],
                    prerequisite_skill_ids=task.prerequisite_skill_ids or [],
                    requires_assessment=task.requires_assessment,
                    status=task.status,
                    is_unlocked=prereq_met,
                    hours_spent=round(spent, 1),
                )
            )
        phases_out.append(
            RoadmapPhaseOut(
                id=phase.id,
                phase_number=phase.phase_number,
                title=phase.title,
                description=phase.description,
                tasks=tasks_out,
            )
        )

    completion_pct = round((done_tasks / total_tasks) * 100.0, 1) if total_tasks > 0 else 0.0
    return RoadmapResponse(
        id=path.id,
        title=path.title,
        target_role_id=path.target_role_id,
        total_estimated_hours=path.total_estimated_hours,
        weekly_hours=path.weekly_hours,
        estimated_weeks=path.estimated_weeks,
        target_date=path.target_date,
        completion_pct=completion_pct,
        hours_logged=round(hours_logged, 1),
        phases=phases_out,
    )


def update_task_progress(
    db: Session,
    user: User,
    task_id: uuid.UUID,
    new_status: str,
    hours_spent: float | None = None,
    notes: str | None = None,
) -> dict:
    task = db.get(LearningTask, task_id)
    if not task:
        return {}
    phase = db.get(LearningPhase, task.phase_id)
    path = db.get(LearningPath, phase.learning_path_id) if phase else None
    if not path or path.user_id != user.id:
        return {}

    task.status = new_status
    up = db.scalar(select(UserProgress).where(UserProgress.user_id == user.id, UserProgress.task_id == task.id))
    if not up:
        up = UserProgress(
            user_id=user.id,
            task_id=task.id,
            status=new_status,
            hours_spent=hours_spent or 0.0,
            notes=notes,
            completed_at=datetime.now(timezone.utc) if new_status == "completed" else None,
        )
        db.add(up)
    else:
        up.status = new_status
        if hours_spent is not None:
            up.hours_spent = hours_spent
        if notes is not None:
            up.notes = notes
        if new_status == "completed":
            up.completed_at = datetime.now(timezone.utc)

    # Adaptive update: completing a task boosts confidence (NOT marked verified until assessment passes!)
    if new_status == "completed" and task.skill_id:
        us = db.scalar(
            select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == task.skill_id)
        )
        if us:
            if not us.is_verified:
                us.proficiency_level = max(us.proficiency_level, 60)
                us.confidence_score = min(0.8, max(us.confidence_score, 0.7))
        else:
            db.add(
                UserSkill(
                    user_id=user.id,
                    skill_id=task.skill_id,
                    proficiency_level=55,
                    confidence_score=0.65,
                    source="manual",
                    is_verified=False,
                )
            )
    db.commit()

    return {
        "task_id": str(task.id),
        "status": task.status,
        "hours_spent": up.hours_spent,
        "recommend_assessment": new_status == "completed" and task.requires_assessment,
        "message": (
            "Task completed! Take the linked skill assessment to verify mastery."
            if new_status == "completed" and task.requires_assessment
            else "Progress updated."
        ),
    }


def generate_roadmap_for_skills(
    db: Session,
    user: User,
    title: str,
    missing_skill_ids: list[uuid.UUID],
    weekly_hours: int | None = None,
) -> RoadmapResponse:
    """Build and activate a fresh prerequisite-ordered roadmap tailored strictly to the given missing skills."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    hours_per_week = max(1, weekly_hours or (profile.weekly_hours if profile else 10))
    skills_by_id = {s.id: s for s in db.scalars(select(Skill)).all()}
    prereq_map = get_prerequisite_map(db)
    graph = build_prerequisite_graph(db)

    unique_ids = [sid for sid in dict.fromkeys(missing_skill_ids) if sid in skills_by_id]

    # Deactivate previous active roadmaps
    for old in db.scalars(select(LearningPath).where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))).all():
        old.is_active = False

    str_ids = {str(sid) for sid in unique_ids}
    sub = graph.subgraph([n for n in graph.nodes() if n in str_ids])
    ordered_str = list(nx.topological_sort(sub)) if nx.is_directed_acyclic_graph(sub) else list(str_ids)
    for sid in str_ids:
        if sid not in ordered_str:
            ordered_str.append(sid)

    ordered_skills = [skills_by_id[uuid.UUID(s)] for s in ordered_str if uuid.UUID(s) in skills_by_id]
    total_hours = sum(max(4, sk.estimated_hours) for sk in ordered_skills) + (8 if ordered_skills else 0)
    est_weeks = max(1, math.ceil(total_hours / hours_per_week)) if total_hours > 0 else 1

    path = LearningPath(
        user_id=user.id,
        target_role_id=profile.target_role_id if profile else None,
        title=f"{title.strip() or 'Custom Role'} — Personalised Roadmap",
        total_estimated_hours=total_hours,
        weekly_hours=hours_per_week,
        estimated_weeks=est_weeks,
        target_date=profile.target_date if profile else None,
        is_active=True,
    )
    db.add(path)
    db.flush()

    phase_buckets: dict[int, tuple[str, list[Skill]]] = {}
    for sk in ordered_skills:
        bucket_idx, bucket_title = _phase_bucket(sk.category)
        phase_buckets.setdefault(bucket_idx, (bucket_title, []))[1].append(sk)

    current_week = 1
    week_acc = 0.0
    order_counter = 0

    for phase_num, idx in enumerate(sorted(phase_buckets.keys()), start=1):
        p_title, items = phase_buckets[idx]
        phase = LearningPhase(
            learning_path_id=path.id,
            phase_number=phase_num,
            title=f"Phase {phase_num}: {p_title}",
            description=f"Close missing skill gaps for {title}: {', '.join(i.name for i in items)}.",
        )
        db.add(phase)
        db.flush()

        for sk in items:
            skill_hours = float(max(4, sk.estimated_hours))
            if week_acc + skill_hours > hours_per_week and week_acc > 0:
                current_week += 1
                week_acc = 0.0
            week_acc += skill_hours
            order_counter += 1

            res_links = db.scalars(select(ResourceSkill).where(ResourceSkill.skill_id == sk.id)).all()
            res_ids = [str(r.resource_id) for r in res_links[:4]]
            prereq_ids = [str(p.id) for p in prereq_map.get(sk.id, [])]

            db.add(
                LearningTask(
                    phase_id=phase.id,
                    skill_id=sk.id,
                    week_number=current_week,
                    order_index=order_counter,
                    title=f"Master {sk.name}",
                    description=f"{sk.name} was detected as missing from your profile for '{title}'. {sk.description}",
                    estimated_hours=skill_hours,
                    practical_exercise=f"Apply {sk.name} in a focused mini-project tailored to '{title}' and validate via its skill assessment.",
                    recommended_resource_ids=res_ids,
                    prerequisite_skill_ids=prereq_ids,
                    requires_assessment=True,
                    status="not_started",
                )
            )

    capstone = LearningPhase(
        learning_path_id=path.id,
        phase_number=len(phase_buckets) + 1,
        title=f"Phase {len(phase_buckets) + 1}: Applied Verification & Readiness",
        description=f"Combine your skills for '{title}' and pass the linked assessments.",
    )
    db.add(capstone)
    db.flush()
    db.add(
        LearningTask(
            phase_id=capstone.id,
            skill_id=None,
            week_number=current_week + (1 if ordered_skills else 0),
            order_index=order_counter + 1,
            title=(
                f"Portfolio Project & Interview Prep for {title}"
                if ordered_skills
                else f"Interview Prep & Mock Assessments for {title}"
            ),
            description=(
                "Synthesise the missing skills you just learned into a documented portfolio deliverable."
                if ordered_skills
                else "You matched every extracted skill! Verify your mastery with assessments and sharpen interview answers."
            ),
            estimated_hours=8.0,
            practical_exercise=f"Build and publish a concise case study matching the requirements of '{title}'.",
            recommended_resource_ids=[],
            prerequisite_skill_ids=[],
            requires_assessment=False,
            status="not_started",
        )
    )

    path.estimated_weeks = max(1, current_week + (1 if ordered_skills else 0))
    db.commit()
    return serialize_roadmap(db, user, path)
