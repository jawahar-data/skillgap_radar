from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.providers.job_providers.base import NormalizedJob


def _strip_html(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw or "")).split())


class JobicyProvider:
    name = "jobicy"
    BASE_URL = "https://jobicy.com/api/v2/remote-jobs"

    def fetch_jobs(self, query: str = "", limit: int = 50) -> list[NormalizedJob]:
        settings = get_settings()
        params: dict = {"count": min(max(limit, 1), 50)}
        if query and query.strip():
            params["tag"] = query.strip()

        with httpx.Client(timeout=settings.job_sync_timeout_seconds, follow_redirects=True) as client:
            resp = client.get(self.BASE_URL, params=params)
            if resp.status_code == 400 and "tag" in params:
                params.pop("tag")
                resp = client.get(self.BASE_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        jobs: list[NormalizedJob] = []
        for item in payload.get("jobs", [])[:limit]:
            title = str(item.get("jobTitle", "")).strip()
            app_url = str(item.get("url", "")).strip()
            if not title or not app_url:
                continue
            desc = _strip_html(item.get("jobDescription", "") or item.get("jobExcerpt", ""))
            posted_at = None
            pub_raw = item.get("pubDate")
            if pub_raw:
                try:
                    posted_at = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                    if posted_at.tzinfo is None:
                        posted_at = posted_at.replace(tzinfo=timezone.utc)
                except ValueError:
                    posted_at = None

            job_type_raw = str(item.get("jobType", "")).lower()
            emp_type = (
                "internship" if "intern" in job_type_raw
                else "contract" if "contract" in job_type_raw
                else "part_time" if "part" in job_type_raw
                else "full_time"
            )
            level_raw = str(item.get("jobLevel", "")).lower()
            exp_level = (
                "intern" if "intern" in level_raw or "intern" in title.lower()
                else "senior" if "senior" in level_raw or "lead" in title.lower() or "director" in title.lower()
                else "entry" if "entry" in level_raw or "junior" in title.lower()
                else "mid"
            )
            geo = str(item.get("jobGeo") or "Worldwide").strip()
            jobs.append(
                NormalizedJob(
                    source_platform=self.name,
                    external_id=str(item.get("id", "")),
                    title=title,
                    company=str(item.get("companyName", "Unknown")).strip(),
                    description=desc[:6000],
                    location=geo,
                    country=geo if geo.lower() not in ("anywhere", "worldwide") else None,
                    is_remote=True,
                    employment_type=emp_type,
                    experience_level=exp_level,
                    salary_min=item.get("annualSalaryMin") or None,
                    salary_max=item.get("annualSalaryMax") or None,
                    salary_currency=item.get("salaryCurrency") or None,
                    application_url=app_url,
                    posted_at=posted_at,
                    is_simulated=False,
                )
            )
        return jobs
