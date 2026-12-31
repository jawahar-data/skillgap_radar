from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.providers.job_providers.base import NormalizedJob


class AdzunaProvider:
    name = "adzuna"

    def fetch_jobs(self, query: str = "data engineer", limit: int = 20) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.adzuna_configured:
            return []
        country = settings.adzuna_country.lower()
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        params = {
            "app_id": settings.adzuna_app_id,
            "app_key": settings.adzuna_app_key,
            "what": query,
            "results_per_page": min(limit, 50),
            "content-type": "application/json",
        }
        with httpx.Client(timeout=settings.job_sync_timeout_seconds, follow_redirects=True) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()

        jobs: list[NormalizedJob] = []
        for item in payload.get("results", []):
            title = str(item.get("title", "")).strip()
            app_url = str(item.get("redirect_url", "")).strip()
            if not title or not app_url:
                continue
            posted_at = None
            created = item.get("created")
            if created:
                try:
                    posted_at = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    if posted_at.tzinfo is None:
                        posted_at = posted_at.replace(tzinfo=timezone.utc)
                except ValueError:
                    posted_at = None
            loc = (item.get("location") or {}).get("display_name") or country.upper()
            jobs.append(
                NormalizedJob(
                    source_platform=self.name,
                    external_id=str(item.get("id", "")),
                    title=title,
                    company=str((item.get("company") or {}).get("display_name") or "Unknown"),
                    description=str(item.get("description", "")).strip()[:6000],
                    location=loc,
                    country=country.upper(),
                    is_remote="remote" in f"{title} {loc}".lower(),
                    employment_type="internship" if "intern" in title.lower() else "full_time",
                    experience_level="intern" if "intern" in title.lower() else ("senior" if "senior" in title.lower() else "mid"),
                    salary_min=item.get("salary_min"),
                    salary_max=item.get("salary_max"),
                    salary_currency="INR" if country == "in" else "USD",
                    application_url=app_url,
                    posted_at=posted_at,
                    is_simulated=False,
                )
            )
        return jobs
