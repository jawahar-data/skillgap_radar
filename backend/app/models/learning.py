from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class LearningResource(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "learning_resources"

    external_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(240), index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # free_course | paid_course | youtube_video | youtube_playlist | documentation | tutorial | practice | certification
    instructor: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), default="beginner", index=True, nullable=False)
    duration_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    language: Mapped[str] = mapped_column(String(40), default="English", index=True, nullable=False)
    is_free: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rating_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    has_certificate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    url: Mapped[str] = mapped_column(String(700), unique=True, nullable=False)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(700), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    resource_skills: Mapped[list["ResourceSkill"]] = relationship(
        back_populates="resource", cascade="all, delete-orphan"
    )


class ResourceSkill(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "resource_skills"
    __table_args__ = (UniqueConstraint("resource_id", "skill_id", name="uq_resource_skill"),)

    resource_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("learning_resources.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )

    resource: Mapped["LearningResource"] = relationship(back_populates="resource_skills")
    skill: Mapped["Skill"] = relationship()


class LearningPath(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "learning_paths"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_role_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("career_roles.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    total_estimated_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    weekly_hours: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    estimated_weeks: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    target_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    phases: Mapped[list["LearningPhase"]] = relationship(
        back_populates="learning_path",
        cascade="all, delete-orphan",
        order_by="LearningPhase.phase_number",
    )


class LearningPhase(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "learning_phases"

    learning_path_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("learning_paths.id", ondelete="CASCADE"), index=True, nullable=False
    )
    phase_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    learning_path: Mapped["LearningPath"] = relationship(back_populates="phases")
    tasks: Mapped[list["LearningTask"]] = relationship(
        back_populates="phase",
        cascade="all, delete-orphan",
        order_by="LearningTask.order_index",
    )


class LearningTask(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "learning_tasks"

    phase_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("learning_phases.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"), index=True, nullable=True
    )
    week_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_hours: Mapped[float] = mapped_column(Float, default=4.0, nullable=False)
    practical_exercise: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommended_resource_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    prerequisite_skill_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    requires_assessment: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="not_started", nullable=False
    )  # not_started | in_progress | completed | verified | needs_revision

    phase: Mapped["LearningPhase"] = relationship(back_populates="tasks")
    skill: Mapped[Optional["Skill"]] = relationship()


class UserProgress(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "user_progress"
    __table_args__ = (UniqueConstraint("user_id", "task_id", name="uq_user_task_progress"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("learning_tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), default="not_started", nullable=False)
    hours_spent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
