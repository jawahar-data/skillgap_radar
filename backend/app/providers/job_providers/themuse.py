from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.providers.job_providers.base import NormalizedJob


def _strip_html(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw or "")).split())


class TheMuseProvider:
    name = "themuse"
    BASE_URL = "https://www.themuse.com/api/public/jobs"

    def fetch_jobs(self, query: str = "", limit: int = 40) -> list[NormalizedJob]:
        settings = get_settings()
        q_low = (query or "").lower().strip()
        results: list[NormalizedJob] = []
        headers = {
            "User-Agent": "SkillGapRadarAI/1.0 (+https://skillgapradar.dev)",
            "Accept": "application/json",
        }

        with httpx.Client(
            timeout=min(settings.job_sync_timeout_seconds, 10),
            follow_redirects=True,
            headers=headers,
        ) as client:
            for page in (0, 1):
                params: dict = {"page": page, "descending": "true"}
                try:
                    resp = client.get(self.BASE_URL, params=params)
                    if resp.status_code in (429, 403):
                        # Rate-limited or blocked transiently — keep anything already fetched without crashing.
                        if results:
                            break
                        resp.raise_for_status()
                    resp.raise_for_status()
                    payload = resp.json()
                except Exception:
                    if results:
                        break
                    raise

                batch = payload.get("results", [])
                if not batch:
                    break
                for item in batch:
                    title = str(item.get("name", "")).strip()
                    refs = item.get("refs") or {}
                    app_url = str(refs.get("landing_page", "")).strip()
                    desc = _strip_html(item.get("contents", ""))
                    if not title or not app_url:
                        continue
                    if q_low and q_low not in title.lower() and q_low not in desc.lower():
                        continue
                    company = str((item.get("company") or {}).get("name", "Unknown")).strip()
                    locs = [str(l.get("name", "")).strip() for l in (item.get("locations") or []) if l.get("name")]
                    loc_str = ", ".join(locs[:2]) if locs else "Global"
                    is_remote = any("remote" in l.lower() or "flexible" in l.lower() for l in locs)
                    levels = " ".join(str(lv.get("name", "")).lower() for lv in (item.get("levels") or []))
                    exp_level = (
                        "intern" if "intern" in levels or "intern" in title.lower()
                        else "senior" if "senior" in levels or "management" in levels or "senior" in title.lower()
                        else "entry" if "entry" in levels or "junior" in title.lower()
                        else "mid"
                    )
                    posted_at = None
                    pub_raw = item.get("publication_date")
                    if pub_raw:
                        try:
                            posted_at = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                            if posted_at.tzinfo is None:
                                posted_at = posted_at.replace(tzinfo=timezone.utc)
                        except ValueError:
                            posted_at = None
                    results.append(
                        NormalizedJob(
                            source_platform=self.name,
                            external_id=str(item.get("id", "")),
                            title=title,
                            company=company,
                            description=desc[:6000],
                            location=loc_str[:160],
                            is_remote=is_remote,
                            employment_type="internship" if exp_level == "intern" else "full_time",
                            experience_level=exp_level,
                            application_url=app_url,
                            posted_at=posted_at,
                            is_simulated=False,
                        )
                    )
                    if len(results) >= limit:
                        return results
        return results
