from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.providers.job_providers.base import NormalizedJob


def _strip_html(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw or "")).split())


class ArbeitnowProvider:
    name = "arbeitnow"
    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"

    def fetch_jobs(self, query: str = "", limit: int = 50) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.enable_arbeitnow_sync:
            return []
        q_low = (query or "").lower().strip()
        results: list[NormalizedJob] = []
        with httpx.Client(timeout=settings.job_sync_timeout_seconds, follow_redirects=True) as client:
            for page in (1, 2, 3):
                resp = client.get(self.BASE_URL, params={"page": page})
                resp.raise_for_status()
                payload = resp.json()
                batch = payload.get("data", [])
                if not batch:
                    break
                for item in batch:
                    title = str(item.get("title", "")).strip()
                    clean_desc = _strip_html(item.get("description", ""))
                    if not title or not item.get("url"):
                        continue
                    if q_low and q_low not in title.lower() and q_low not in clean_desc.lower():
                        continue
                    posted_at = None
                    ts = item.get("created_at")
                    if isinstance(ts, (int, float)):
                        posted_at = datetime.fromtimestamp(ts, tz=timezone.utc)
                    low_title = title.lower()
                    exp = "intern" if "intern" in low_title else ("senior" if "senior" in low_title or "lead" in low_title else "mid")
                    emp = "internship" if "intern" in low_title else "full_time"
                    results.append(
                        NormalizedJob(
                            source_platform=self.name,
                            external_id=str(item.get("slug", "")),
                            title=title,
                            company=str(item.get("company_name", "Unknown")).strip(),
                            description=clean_desc[:6000],
                            location=str(item.get("location") or "Remote").strip(),
                            is_remote=bool(item.get("remote", False)),
                            employment_type=emp,
                            experience_level=exp,
                            application_url=str(item["url"]),
                            posted_at=posted_at,
                            is_simulated=False,
                        )
                    )
                    if len(results) >= limit:
                        return results
        return results
