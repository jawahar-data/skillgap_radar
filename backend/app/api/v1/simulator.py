from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_premium
from app.models.user import User
from app.schemas.domain import SimulatorRequest, SimulatorResponse
from app.services.simulator_service import simulate_skills_impact

router = APIRouter(prefix="/simulator", tags=["What-If Career Simulator"])


@router.post("/skills", response_model=SimulatorResponse)
def simulate_skills(
    payload: SimulatorRequest,
    user: User = Depends(require_premium),
    db: Session = Depends(get_db),
):
    return simulate_skills_impact(db, user, payload.hypothetical_skill_ids)
