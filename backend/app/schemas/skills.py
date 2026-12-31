from __future__ import annotations

import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    category: str
    description: str
    difficulty: str
    estimated_hours: int
    aliases: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)


class UserSkillUpsert(BaseModel):
    skill_id: uuid.UUID
    proficiency_level: int = Field(default=50, ge=0, le=100)
    source: str = Field(default="manual", pattern="^(manual|resume)$")


class BulkUserSkillsRequest(BaseModel):
    skills: list[UserSkillUpsert]


class UserSkillOut(BaseModel):
    skill_id: uuid.UUID
    slug: str
    name: str
    category: str
    proficiency_level: int
    confidence_score: float
    source: str
    is_verified: bool


class CareerRoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    category: str
    description: str
    skill_count: int = 0


class RoleSkillOut(BaseModel):
    skill_id: uuid.UUID
    slug: str
    name: str
    category: str
    difficulty: str
    estimated_hours: int
    importance_weight: float
    is_required: bool
    target_proficiency: int


class SkillGapItem(BaseModel):
    skill_id: uuid.UUID
    slug: str
    name: str
    category: str
    status: str  # existing | improve | missing | optional
    current_proficiency: int
    target_proficiency: int
    is_verified: bool
    is_required: bool
    market_demand_pct: float
    role_importance: float
    prerequisite_importance: float
    gap_severity: float
    priority_score: float
    estimated_hours: int
    difficulty: str
    prerequisites: list[str] = Field(default_factory=list)
    explanation: str


class SkillGapAnalysisResponse(BaseModel):
    target_role_id: Optional[uuid.UUID]
    target_role_title: Optional[str]
    readiness_score: float
    total_role_skills: int
    existing_count: int
    improve_count: int
    missing_count: int
    optional_count: int
    jobs_analysed: int
    simulated_jobs_included: int
    existing_skills: list[SkillGapItem]
    skills_to_improve: list[SkillGapItem]
    missing_skills: list[SkillGapItem]
    optional_skills: list[SkillGapItem]


class SkillGraphNode(BaseModel):
    id: str
    slug: str
    name: str
    category: str
    difficulty: str
    estimated_hours: int


class SkillGraphEdge(BaseModel):
    source: str
    target: str


class SkillGraphResponse(BaseModel):
    is_dag_valid: bool
    nodes: list[SkillGraphNode]
    edges: list[SkillGraphEdge]
    topological_order: list[str]
