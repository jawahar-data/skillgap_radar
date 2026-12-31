from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.providers.job_providers.base import NormalizedJob


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return " ".join(text.split())


def _infer_employment_type(job_type: str) -> str:
    low = (job_type or "").lower()
    if "intern" in low:
        return "internship"
    if "contract" in low or "freelance" in low:
        return "contract"
    if "part" in low:
        return "part_time"
    return "full_time"


def _infer_experience(title: str, desc: str) -> str:
    combined = f"{title} {desc[:500]}".lower()
    if "intern" in combined:
        return "intern"
    if any(k in combined for k in ("senior", "staff", "principal", "lead")):
        return "senior"
    if any(k in combined for k in ("junior", "entry", "graduate", "fresher")):
        return "entry"
    return "mid"


class RemotiveProvider:
    name = "remotive"
    BASE_URL = "https://remotive.com/api/remote-jobs"

    def fetch_jobs(self, query: str = "data engineer", limit: int = 25) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.enable_remotive_sync:
            return []
        params = {"search": query, "limit": limit}
        with httpx.Client(timeout=settings.job_sync_timeout_seconds, follow_redirects=True) as client:
            resp = client.get(self.BASE_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        jobs: list[NormalizedJob] = []
        for item in payload.get("jobs", [])[:limit]:
            posted_at = None
            pub_raw = item.get("publication_date")
            if pub_raw:
                try:
                    posted_at = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                    if posted_at.tzinfo is None:
                        posted_at = posted_at.replace(tzinfo=timezone.utc)
                except ValueError:
                    posted_at = None
            clean_desc = _strip_html(item.get("description", ""))
            title = str(item.get("title", "")).strip()
            if not title or not item.get("url"):
                continue
            jobs.append(
                NormalizedJob(
                    source_platform=self.name,
                    external_id=str(item.get("id", "")),
                    title=title,
                    company=str(item.get("company_name", "Unknown")).strip(),
                    description=clean_desc[:6000],
                    location=str(item.get("candidate_required_location") or "Remote").strip(),
                    is_remote=True,
                    employment_type=_infer_employment_type(item.get("job_type", "")),
                    experience_level=_infer_experience(title, clean_desc),
                    application_url=str(item["url"]),
                    posted_at=posted_at,
                    is_simulated=False,
                )
            )
        return jobs
