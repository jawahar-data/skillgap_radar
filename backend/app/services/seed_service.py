from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import (
    Assessment,
    CareerRole,
    JobListing,
    JobSkill,
    LearningResource,
    NotificationPreference,
    Question,
    ResourceSkill,
    RoleSkill,
    Skill,
    SkillAlias,
    SkillDependency,
    Subscription,
    SubscriptionPlan,
    User,
    UserProfile,
    UserSkill,
)


def _norm(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _load_json(seed_dir: Path, filename: str) -> list[dict]:
    path = seed_dir / filename
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def seed_database(db: Session) -> dict[str, int]:
    """Idempotently populate taxonomy, roles, curated resources, demo jobs, assessments, plans, and dev users."""
    settings = get_settings()
    seed_dir = settings.seed_data_dir
    counts: dict[str, int] = {}

    # 1. Skills & Aliases
    skills_data = _load_json(seed_dir, "skills.json")
    skill_by_slug: dict[str, Skill] = {s.slug: s for s in db.scalars(select(Skill)).all()}
    seen_alias_norms: set[str] = {a for a in db.scalars(select(SkillAlias.alias_normalized)).all()}
    added_skills = 0
    for item in skills_data:
        slug = item["slug"]
        skill = skill_by_slug.get(slug)
        if not skill:
            skill = Skill(
                slug=slug,
                name=item["name"],
                category=item["category"],
                description=item.get("description", ""),
                difficulty=item.get("difficulty", "intermediate"),
                estimated_hours=int(item.get("estimated_hours", 20)),
            )
            db.add(skill)
            db.flush()
            skill_by_slug[slug] = skill
            added_skills += 1

        # Canonical name + explicit aliases (deduplicated globally)
        all_aliases = [item["name"], slug.replace("-", " ")] + item.get("aliases", [])
        for raw_alias in all_aliases:
            alias_norm = _norm(raw_alias)
            if not alias_norm or alias_norm in seen_alias_norms:
                continue
            seen_alias_norms.add(alias_norm)
            db.add(SkillAlias(skill_id=skill.id, alias=raw_alias.strip(), alias_normalized=alias_norm))
    db.flush()
    counts["skills_added"] = added_skills

    # 2. Skill Prerequisite Dependencies
    added_deps = 0
    for item in skills_data:
        skill = skill_by_slug.get(item["slug"])
        if not skill:
            continue
        for prereq_slug in item.get("prerequisites", []):
            prereq = skill_by_slug.get(prereq_slug)
            if not prereq or prereq.id == skill.id:
                continue
            exists = db.scalar(
                select(SkillDependency).where(
                    SkillDependency.skill_id == skill.id,
                    SkillDependency.prerequisite_id == prereq.id,
                )
            )
            if not exists:
                db.add(SkillDependency(skill_id=skill.id, prerequisite_id=prereq.id))
                added_deps += 1
    db.flush()
    counts["dependencies_added"] = added_deps

    # 3. Career Roles & RoleSkill mappings
    roles_data = _load_json(seed_dir, "career_roles.json")
    role_by_slug: dict[str, CareerRole] = {r.slug: r for r in db.scalars(select(CareerRole)).all()}
    added_roles = 0
    for item in roles_data:
        slug = item["slug"]
        role = role_by_slug.get(slug)
        if not role:
            role = CareerRole(
                slug=slug,
                title=item["title"],
                category=item.get("category", "Engineering"),
                description=item.get("description", ""),
            )
            db.add(role)
            db.flush()
            role_by_slug[slug] = role
            added_roles += 1
        for rs in item.get("skills", []):
            skill = skill_by_slug.get(rs["slug"])
            if not skill:
                continue
            exists = db.scalar(
                select(RoleSkill).where(RoleSkill.role_id == role.id, RoleSkill.skill_id == skill.id)
            )
            if not exists:
                db.add(
                    RoleSkill(
                        role_id=role.id,
                        skill_id=skill.id,
                        importance_weight=float(rs.get("weight", 0.5)),
                        is_required=bool(rs.get("required", True)),
                        target_proficiency=int(rs.get("target", 70)),
                    )
                )
    db.flush()
    counts["roles_added"] = added_roles

    # 4. Curated Learning Resources
    resources_data = _load_json(seed_dir, "learning_resources.json")
    added_resources = 0
    for item in resources_data:
        existing = db.scalar(select(LearningResource).where(LearningResource.url == item["url"]))
        if not existing:
            res = LearningResource(
                title=item["title"],
                provider=item["provider"],
                resource_type=item["resource_type"],
                instructor=item.get("instructor"),
                description=item.get("description", ""),
                difficulty=item.get("difficulty", "beginner"),
                duration_hours=item.get("duration_hours"),
                language=item.get("language", "English"),
                is_free=bool(item.get("is_free", True)),
                price=item.get("price"),
                currency=item.get("currency"),
                rating=item.get("rating"),
                rating_count=item.get("rating_count"),
                has_certificate=bool(item.get("has_certificate", False)),
                url=item["url"],
                is_simulated=False,
                published_at=datetime.now(timezone.utc) - timedelta(days=90),
            )
            db.add(res)
            db.flush()
            added_resources += 1
            for s_slug in item.get("skills", []):
                skill = skill_by_slug.get(s_slug)
                if skill:
                    db.add(ResourceSkill(resource_id=res.id, skill_id=skill.id))
    db.flush()
    counts["resources_added"] = added_resources

    # 5. Clearly Labelled Simulated Demo Jobs (so app works offline without API keys)
    demo_jobs = _load_json(seed_dir, "demo_jobs.json")
    added_jobs = 0
    for idx, item in enumerate(demo_jobs):
        dedupe_hash = hashlib.sha256(
            f"sample_demo|{item['title'].lower()}|{item['company'].lower()}|{item['location'].lower()}".encode("utf-8")
        ).hexdigest()
        if db.scalar(select(JobListing).where(JobListing.dedupe_hash == dedupe_hash)):
            continue
        role = role_by_slug.get(item.get("role_slug", ""))
        job = JobListing(
            external_id=item.get("external_id"),
            source_platform="sample_demo",
            is_simulated=True,
            dedupe_hash=dedupe_hash,
            title=item["title"],
            company=item["company"],
            description=item["description"],
            location=item["location"],
            country=item.get("country"),
            is_remote=bool(item.get("is_remote", False)),
            employment_type=item.get("employment_type", "full_time"),
            experience_level=item.get("experience_level", "entry"),
            classified_role_id=role.id if role else None,
            salary_min=item.get("salary_min"),
            salary_max=item.get("salary_max"),
            salary_currency=item.get("salary_currency"),
            application_url=item["application_url"],
            posted_at=datetime.now(timezone.utc) - timedelta(days=idx + 1),
            fetched_at=datetime.now(timezone.utc),
        )
        db.add(job)
        db.flush()
        added_jobs += 1
        seen_skills: set[str] = set()
        for s_slug in item.get("required_skills", []):
            skill = skill_by_slug.get(s_slug)
            if skill and s_slug not in seen_skills:
                db.add(JobSkill(job_id=job.id, skill_id=skill.id, is_required=True))
                seen_skills.add(s_slug)
        for s_slug in item.get("preferred_skills", []):
            skill = skill_by_slug.get(s_slug)
            if skill and s_slug not in seen_skills:
                db.add(JobSkill(job_id=job.id, skill_id=skill.id, is_required=False))
                seen_skills.add(s_slug)
    db.flush()
    counts["demo_jobs_added"] = added_jobs

    # 6. Assessments & Question Bank
    assessments_data = _load_json(seed_dir, "assessments.json")
    added_assessments = 0
    for item in assessments_data:
        skill = skill_by_slug.get(item["skill_slug"])
        if not skill:
            continue
        existing = db.scalar(
            select(Assessment).where(Assessment.skill_id == skill.id, Assessment.title == item["title"])
        )
        if existing:
            continue
        assessment = Assessment(
            skill_id=skill.id,
            title=item["title"],
            description=item.get("description", ""),
            difficulty=item.get("difficulty", "intermediate"),
            passing_score=int(item.get("passing_score", 70)),
        )
        db.add(assessment)
        db.flush()
        added_assessments += 1
        for q in item.get("questions", []):
            db.add(
                Question(
                    assessment_id=assessment.id,
                    skill_id=skill.id,
                    question_type=q.get("question_type", "mcq"),
                    prompt=q["prompt"],
                    options=q["options"],
                    correct_answer=q["correct_answer"],
                    explanation=q.get("explanation", ""),
                    difficulty=q.get("difficulty", "intermediate"),
                )
            )
    db.flush()
    counts["assessments_added"] = added_assessments

    # 7. Subscription Plans (configurable prices from env)
    plans_spec = [
        {
            "code": "free",
            "name": "Free",
            "description": "Start mapping your skill gaps and browsing job listings.",
            "price": 0.0,
            "billing_period": "none",
            "google_play_product_id": None,
            "features": [
                "Profile setup & resume skill extraction",
                "Target career selection",
                "Current skill profile & missing skills list",
                "Skills to improve overview",
                "Basic job listings & search filters",
            ],
        },
        {
            "code": "premium_monthly",
            "name": "Premium Monthly",
            "description": "Full adaptive career intelligence billed monthly.",
            "price": float(settings.premium_monthly_price_inr),
            "billing_period": "monthly",
            "google_play_product_id": "skillgap_premium_monthly",
            "features": [
                "Detailed job-match percentages & gap explanations",
                "Personalised course & YouTube recommendations",
                "Dynamic prerequisite-ordered learning roadmap",
                "Skill assessments & verified skill badges",
                "Adaptive progress tracking & weekly schedules",
                "What-if career simulator",
                "Personalised job alerts",
            ],
        },
        {
            "code": "premium_annual",
            "name": "Premium Annual",
            "description": "Best value — save over 40% with annual billing.",
            "price": float(settings.premium_annual_price_inr),
            "billing_period": "annual",
            "google_play_product_id": "skillgap_premium_annual",
            "features": [
                "Everything in Premium Monthly",
                "Priority roadmap recalculation",
                "Annual career progress analytics",
                "Save compared to 12 monthly payments",
            ],
        },
    ]
    plan_by_code: dict[str, SubscriptionPlan] = {}
    for p in plans_spec:
        plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == p["code"]))
        if not plan:
            plan = SubscriptionPlan(
                code=p["code"],
                name=p["name"],
                description=p["description"],
                price=p["price"],
                currency="INR",
                billing_period=p["billing_period"],
                features=p["features"],
                google_play_product_id=p["google_play_product_id"],
            )
            db.add(plan)
            db.flush()
        plan_by_code[plan.code] = plan

    # 8. Remove any legacy demo accounts left over from development stage
    legacy_demo_emails = (
        "free.demo@skillgapradar.dev",
        "premium.demo@skillgapradar.dev",
        "admin.demo@skillgapradar.dev",
    )
    removed_demos = 0
    for demo_email in legacy_demo_emails:
        demo_user = db.scalar(select(User).where(User.email == demo_email))
        if demo_user:
            db.delete(demo_user)
            removed_demos += 1
    if removed_demos:
        db.flush()
    counts["removed_demo_accounts"] = removed_demos

    # 9. Single env-driven Owner account with ₹999/yr Premium Annual subscription
    #    Configure OWNER_EMAIL, OWNER_NAME, and OWNER_PASSWORD strictly via environment variables (never in code/Git).
    owner_email = settings.owner_email.lower().strip()
    owner_password = settings.owner_password
    owner_plan = plan_by_code.get("premium_annual")
    if owner_email and owner_password:
        owner_user = db.scalar(select(User).where(User.email == owner_email))
        if not owner_user:
            owner_user = User(
                email=owner_email,
                password_hash=hash_password(owner_password),
                full_name=settings.owner_name.strip() or "SkillGap Owner",
                country="India",
                preferred_language="English",
                role="admin",
                is_verified=True,
                is_active=True,
            )
            db.add(owner_user)
            db.flush()
            db.add(UserProfile(user_id=owner_user.id))
            db.add(NotificationPreference(user_id=owner_user.id))
        else:
            owner_user.role = "admin"
            owner_user.is_verified = True
            owner_user.is_active = True

        if owner_plan:
            active_annual = db.scalar(
                select(Subscription).where(
                    Subscription.user_id == owner_user.id,
                    Subscription.plan_id == owner_plan.id,
                    Subscription.status == "active",
                )
            )
            if not active_annual:
                # Deactivate any prior free/other active subscriptions so only ₹999 Premium Annual is active
                for old_sub in db.scalars(
                    select(Subscription).where(
                        Subscription.user_id == owner_user.id,
                        Subscription.status == "active",
                    )
                ).all():
                    old_sub.status = "expired"
                db.add(
                    Subscription(
                        user_id=owner_user.id,
                        plan_id=owner_plan.id,
                        status="active",
                        provider="owner_grant",
                        purchase_token=f"owner_annual_999_{owner_user.id}",
                        starts_at=datetime.now(timezone.utc),
                        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
                        auto_renew=False,
                    )
                )
        counts["owner_account_ready"] = 1

    db.commit()
    return counts
