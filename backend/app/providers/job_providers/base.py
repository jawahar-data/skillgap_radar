from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Protocol


@dataclass
class NormalizedJob:
    source_platform: str
    title: str
    company: str
    description: str
    location: str
    application_url: str
    external_id: Optional[str] = None
    country: Optional[str] = None
    is_remote: bool = False
    employment_type: str = "full_time"
    experience_level: str = "entry"
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    posted_at: Optional[datetime] = None
    is_simulated: bool = False


class JobProvider(Protocol):
    name: str

    def fetch_jobs(self, query: str = "data engineer", limit: int = 25) -> list[NormalizedJob]:
        ...
