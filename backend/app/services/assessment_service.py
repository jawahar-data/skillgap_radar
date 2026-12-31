from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import Assessment, AssessmentAttempt, Question
from app.models.learning import LearningPath, LearningPhase, LearningTask
from app.models.skill import Skill, UserSkill
from app.models.user import User
from app.schemas.domain import AssessmentResultOut
from app.services.skill_engine import get_prerequisite_map


def ensure_assessment_for_skill(db: Session, skill: Skill) -> Assessment:
    """Return an existing active assessment for `skill` or dynamically generate a skill-specific readiness quiz."""
    existing = db.scalar(
        select(Assessment).where(Assessment.skill_id == skill.id, Assessment.is_active.is_(True))
    )
    if existing:
        return existing

    prereqs = [p.name for p in get_prerequisite_map(db).get(skill.id, [])]
    prereq_label = prereqs[0] if prereqs else "Foundational problem-solving"

    assessment = Assessment(
        skill_id=skill.id,
        title=f"{skill.name} Readiness Check",
        description=f"Adaptive skill check generated for {skill.name} ({skill.category}). Passing verifies proficiency.",
        difficulty=skill.difficulty,
        passing_score=70,
    )
    db.add(assessment)
    db.flush()

    questions_spec = [
        {
            "question_type": "mcq",
            "prompt": f"Which category best describes the core focus of {skill.name}?",
            "options": [
                skill.category,
                "Hardware Firmware Design",
                "Payroll Accounting",
                "Video Color Grading",
            ],
            "correct_answer": skill.category,
            "explanation": f"{skill.name} belongs to the {skill.category} domain: {skill.description}",
            "difficulty": "beginner",
        },
        {
            "question_type": "scenario",
            "prompt": f"When applying {skill.name} in a production workflow, which practice is MOST reliable?",
            "options": [
                "Document assumptions, validate outputs with automated checks, and handle errors explicitly",
                "Skip testing and deploy directly from a local notebook",
                "Hardcode credentials inside shared scripts",
                "Ignore downstream consumer requirements",
            ],
            "correct_answer": "Document assumptions, validate outputs with automated checks, and handle errors explicitly",
            "explanation": f"Reliable {skill.name} delivery always pairs clear documentation, validation, and explicit error handling.",
            "difficulty": skill.difficulty,
        },
        {
            "question_type": "mcq",
            "prompt": f"Which foundational skill directly supports learning and applying {skill.name} effectively?",
            "options": [
                prereq_label,
                "Graphic Print Typesetting",
                "Mechanical CAD Drafting",
                "Manual Data Entry Only",
            ],
            "correct_answer": prereq_label,
            "explanation": (
                f"{prereq_label} is mapped as a prerequisite for {skill.name} in the SkillGap Radar dependency graph."
                if prereqs
                else f"Strong {prereq_label.lower()} underpins effective mastery of {skill.name}."
            ),
            "difficulty": "intermediate",
        },
    ]
    for q in questions_spec:
        db.add(
            Question(
                assessment_id=assessment.id,
                skill_id=skill.id,
                question_type=q["question_type"],
                prompt=q["prompt"],
                options=q["options"],
                correct_answer=q["correct_answer"],
                explanation=q["explanation"],
                difficulty=q["difficulty"],
                source="SkillGap Radar Adaptive Generator",
            )
        )
    db.commit()
    db.refresh(assessment)
    return assessment


def submit_assessment(
    db: Session,
    user: User,
    assessment: Assessment,
    answers: dict[str, str],
) -> AssessmentResultOut:
    questions = db.scalars(
        select(Question).where(Question.assessment_id == assessment.id, Question.is_active.is_(True))
    ).all()
    skill = db.get(Skill, assessment.skill_id)
    skill_name = skill.name if skill else "Skill"

    correct = 0
    strengths: list[str] = []
    weak_areas: list[str] = []
    feedback: list[dict] = []

    for q in questions:
        chosen = (answers.get(str(q.id)) or "").strip()
        is_right = chosen.lower() == q.correct_answer.strip().lower()
        if is_right:
            correct += 1
            strengths.append(f"{q.question_type.upper()}: {q.prompt[:70]}...")
        else:
            weak_areas.append(f"{q.question_type.upper()}: {q.prompt[:70]}...")
        feedback.append(
            {
                "question_id": str(q.id),
                "prompt": q.prompt,
                "chosen_answer": chosen,
                "correct_answer": q.correct_answer,
                "is_correct": is_right,
                "explanation": q.explanation,
            }
        )

    score = round((correct / len(questions)) * 100.0, 1) if questions else 0.0
    passed = score >= assessment.passing_score

    recommended_revision: list[str] = []
    if passed:
        # Update skill to assessment-VERIFIED proficiency!
        us = db.scalar(
            select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == assessment.skill_id)
        )
        new_prof = int(max(70, min(100, score)))
        if us:
            us.proficiency_level = max(us.proficiency_level, new_prof)
            us.confidence_score = 0.95
            us.source = "assessment"
            us.is_verified = True
        else:
            db.add(
                UserSkill(
                    user_id=user.id,
                    skill_id=assessment.skill_id,
                    proficiency_level=new_prof,
                    confidence_score=0.95,
                    source="assessment",
                    is_verified=True,
                )
            )
        # Mark matching roadmap tasks as verified
        active_paths = db.scalars(
            select(LearningPath).where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))
        ).all()
        for p in active_paths:
            for ph in db.scalars(select(LearningPhase).where(LearningPhase.learning_path_id == p.id)).all():
                for t in db.scalars(
                    select(LearningTask).where(LearningTask.phase_id == ph.id, LearningTask.skill_id == assessment.skill_id)
                ).all():
                    t.status = "verified"
    else:
        recommended_revision = [
            f"Revisit beginner-friendly tutorials for {skill_name} before retaking.",
            f"Review {len(weak_areas)} missed question explanation(s) and practise hands-on exercises.",
            f"Target score to verify proficiency is {assessment.passing_score}% (current: {score}%).",
        ]
        # Mark matching roadmap task as needs_revision — do NOT mark mastered!
        active_paths = db.scalars(
            select(LearningPath).where(LearningPath.user_id == user.id, LearningPath.is_active.is_(True))
        ).all()
        for p in active_paths:
            for ph in db.scalars(select(LearningPhase).where(LearningPhase.learning_path_id == p.id)).all():
                for t in db.scalars(
                    select(LearningTask).where(LearningTask.phase_id == ph.id, LearningTask.skill_id == assessment.skill_id)
                ).all():
                    if t.status != "verified":
                        t.status = "needs_revision"

    attempt = AssessmentAttempt(
        user_id=user.id,
        assessment_id=assessment.id,
        score=score,
        passed=passed,
        answers=answers,
        strengths=strengths[:5],
        weak_areas=weak_areas[:5],
        recommended_revision=recommended_revision,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return AssessmentResultOut(
        attempt_id=attempt.id,
        assessment_id=assessment.id,
        skill_name=skill_name,
        score=score,
        passed=passed,
        passing_score=assessment.passing_score,
        strengths=strengths[:5],
        weak_areas=weak_areas[:5],
        recommended_revision=recommended_revision,
        question_feedback=feedback,
        skill_verified=passed,
        submitted_at=attempt.submitted_at,
    )
