from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


# --- Resumes ---
class ExtractedSkillCandidate(BaseModel):
    skill_id: uuid.UUID
    slug: str
    name: str
    category: str
    matched_term: str
    suggested_proficiency: int
    confidence: float


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    consent_given: bool
    status: str
    parsed_data: Optional[dict[str, Any]] = None
    created_at: datetime


class ResumeConfirmRequest(BaseModel):
    skills: list[dict[str, Any]]  # [{"skill_id": "...", "proficiency_level": 50}]


# --- Jobs ---
class JobListingOut(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    description: str
    location: str
    country: Optional[str] = None
    is_remote: bool
    employment_type: str
    experience_level: str
    classified_role_id: Optional[uuid.UUID] = None
    classified_role_title: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    application_url: str
    source_platform: str
    is_simulated: bool
    posted_at: Optional[datetime] = None
    fetched_at: datetime
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    # Match preview (detailed breakdown gated for Premium)
    match_score: Optional[float] = None
    match_locked: bool = False


class JobMatchDetailResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    source_platform: str
    is_simulated: bool
    application_url: str
    match_score: float
    required_coverage: float
    preferred_coverage: float
    experience_score: float
    semantic_score: float
    matched_skills: list[str]
    missing_required: list[str]
    missing_preferred: list[str]
    explanation: str
    disclaimer: str = "Match percentage reflects skill alignment against this listing, not hiring probability."


# --- Learning Resources ---
class LearningResourceOut(BaseModel):
    id: uuid.UUID
    title: str
    provider: str
    resource_type: str
    instructor: Optional[str] = None
    description: str
    difficulty: str
    duration_hours: Optional[float] = None
    language: str
    is_free: bool
    price: Optional[float] = None
    currency: Optional[str] = None
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    has_certificate: bool
    url: str
    thumbnail_url: Optional[str] = None
    is_simulated: bool
    skills: list[str] = Field(default_factory=list)
    recommendation_score: Optional[float] = None
    availability_note: Optional[str] = None
    published_at: Optional[datetime] = None


# --- Roadmap ---
class RoadmapGenerateRequest(BaseModel):
    target_role_id: Optional[uuid.UUID] = None
    weekly_hours: Optional[int] = Field(default=None, ge=1, le=80)
    target_date: Optional[date] = None
    include_optional: bool = False


class RoadmapTaskOut(BaseModel):
    id: uuid.UUID
    phase_id: uuid.UUID
    skill_id: Optional[uuid.UUID] = None
    skill_name: Optional[str] = None
    week_number: int
    order_index: int
    title: str
    description: str
    estimated_hours: float
    practical_exercise: str
    recommended_resource_ids: list[str]
    prerequisite_skill_ids: list[str]
    requires_assessment: bool
    status: str
    is_unlocked: bool = True
    hours_spent: float = 0.0


class RoadmapPhaseOut(BaseModel):
    id: uuid.UUID
    phase_number: int
    title: str
    description: str
    tasks: list[RoadmapTaskOut]


class RoadmapResponse(BaseModel):
    id: uuid.UUID
    title: str
    target_role_id: Optional[uuid.UUID]
    total_estimated_hours: int
    weekly_hours: int
    estimated_weeks: int
    target_date: Optional[date]
    completion_pct: float
    hours_logged: float
    phases: list[RoadmapPhaseOut]


class TaskUpdateRequest(BaseModel):
    status: str = Field(pattern="^(not_started|in_progress|completed|needs_revision)$")
    hours_spent: Optional[float] = Field(default=None, ge=0, le=500)
    notes: Optional[str] = Field(default=None, max_length=1000)


# --- Assessments ---
class QuestionOut(BaseModel):
    id: uuid.UUID
    question_type: str
    prompt: str
    options: list[str]
    difficulty: str


class AssessmentSummaryOut(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    skill_name: str
    title: str
    description: str
    difficulty: str
    passing_score: int
    question_count: int


class AssessmentDetailOut(AssessmentSummaryOut):
    questions: list[QuestionOut]


class AssessmentSubmitRequest(BaseModel):
    answers: dict[str, str]  # {question_id: selected_option}


class AssessmentResultOut(BaseModel):
    attempt_id: uuid.UUID
    assessment_id: uuid.UUID
    skill_name: str
    score: float
    passed: bool
    passing_score: int
    strengths: list[str]
    weak_areas: list[str]
    recommended_revision: list[str]
    question_feedback: list[dict[str, Any]]
    skill_verified: bool
    submitted_at: datetime


# --- Simulator ---
class SimulatorRequest(BaseModel):
    hypothetical_skill_ids: list[uuid.UUID] = Field(min_length=1)


class SimulatorStepOut(BaseModel):
    skill_id: uuid.UUID
    skill_name: str
    projected_match_score: float
    incremental_gain: float
    estimated_hours: int
    estimated_min_cost_inr: float


class SimulatorResponse(BaseModel):
    disclaimer: str = "Estimates are model-based projections of skill coverage and do not guarantee hiring or salary outcomes."
    current_match_score: float
    projected_match_score: float
    current_matching_jobs: int
    projected_matching_jobs: int
    additional_matching_jobs: int
    total_estimated_hours: int
    estimated_total_min_cost_inr: float
    suggested_learning_order: list[str]
    remaining_skill_gaps: list[str]
    step_by_step: list[SimulatorStepOut]


# --- Subscriptions ---
class SubscriptionPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str
    price: float
    currency: str
    billing_period: str
    features: list[str]
    google_play_product_id: Optional[str] = None


class SubscriptionStatusOut(BaseModel):
    is_premium: bool
    plan_code: str
    plan_name: str
    status: str
    provider: str
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    grace_until: Optional[datetime] = None
    auto_renew: bool = False
    billing_env: str


class SubscriptionVerifyRequest(BaseModel):
    plan_code: str = Field(pattern="^(premium_monthly|premium_annual)$")
    purchase_token: str = Field(min_length=4, max_length=300)
    provider: str = Field(default="sandbox", pattern="^(sandbox|google_play)$")


# --- Notifications ---
class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    title: str
    body: str
    is_read: bool
    payload: Optional[dict[str, Any]] = None
    created_at: datetime


class NotificationPreferencesSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_alerts: bool = True
    learning_reminders: bool = True
    assessment_reminders: bool = True
    roadmap_deadlines: bool = True
    weekly_summary: bool = True
    subscription_updates: bool = True
