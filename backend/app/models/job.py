from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin, utcnow


class JobListing(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "job_listings"

    external_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    source_platform: Mapped[str] = mapped_column(String(60), index=True, nullable=False)  # remotive | arbeitnow | adzuna | admin_import | sample_demo
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    dedupe_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    title: Mapped[str] = mapped_column(String(220), index=True, nullable=False)
    company: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="Remote", nullable=False)
    country: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    employment_type: Mapped[str] = mapped_column(String(40), default="full_time", nullable=False, index=True)  # internship | full_time | contract | part_time
    experience_level: Mapped[str] = mapped_column(String(40), default="entry", nullable=False, index=True)  # intern | entry | mid | senior

    classified_role_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("career_roles.id", ondelete="SET NULL"), index=True, nullable=True
    )

    salary_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    application_url: Mapped[str] = mapped_column(String(700), nullable=False)
    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    classified_role: Mapped[Optional["CareerRole"]] = relationship()
    job_skills: Mapped[list["JobSkill"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class JobSkill(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "job_skills"
    __table_args__ = (UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),)

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("job_listings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    job: Mapped["JobListing"] = relationship(back_populates="job_skills")
    skill: Mapped["Skill"] = relationship()


class JobMatch(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "job_matches"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_match"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("job_listings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    required_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    preferred_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    experience_score: Mapped[float] = mapped_column(Float, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    matched_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_required: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_preferred: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
