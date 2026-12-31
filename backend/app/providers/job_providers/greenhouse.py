from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.providers.job_providers.base import NormalizedJob

# Official public Greenhouse career boards for renowned global employers.
# No scraping and no API keys required — served directly from Greenhouse's public Job Board API.
RENOWNED_GREENHOUSE_BOARDS: list[tuple[str, str, str]] = [
    ("stripe", "Stripe", "stripe.com"),
    ("airbnb", "Airbnb", "airbnb.com"),
    ("cloudflare", "Cloudflare", "cloudflare.com"),
    ("datadog", "Datadog", "datadoghq.com"),
    ("databricks", "Databricks", "databricks.com"),
    ("coinbase", "Coinbase", "coinbase.com"),
    ("figma", "Figma", "figma.com"),
    ("mongodb", "MongoDB", "mongodb.com"),
    ("gitlab", "GitLab", "gitlab.com"),
    ("anthropic", "Anthropic", "anthropic.com"),
    ("dropbox", "Dropbox", "dropbox.com"),
    ("elastic", "Elastic", "elastic.co"),
    ("discord", "Discord", "discord.com"),
    ("twilio", "Twilio", "twilio.com"),
    ("reddit", "Reddit", "reddit.com"),
    ("robinhood", "Robinhood", "robinhood.com"),
    ("pinterest", "Pinterest", "pinterest.com"),
    ("instacart", "Instacart", "instacart.com"),
]


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return " ".join(text.split())


class GreenhouseVerifiedProvider:
    name = "greenhouse_verified"

    def fetch_jobs(self, query: str = "", limit: int = 45) -> list[NormalizedJob]:
        settings = get_settings()
        q_low = (query or "").lower().strip()
        per_company_cap = 3 if not q_low else 5
        results: list[NormalizedJob] = []

        with httpx.Client(timeout=min(settings.job_sync_timeout_seconds, 8), follow_redirects=True) as client:
            for slug, display_name, _domain in RENOWNED_GREENHOUSE_BOARDS:
                if len(results) >= limit:
                    break
                url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
                try:
                    resp = client.get(url, params={"content": "true"})
                    if resp.status_code != 200:
                        continue
                    payload = resp.json()
                except Exception:
                    continue

                company_added = 0
                for item in payload.get("jobs", []):
                    if company_added >= per_company_cap or len(results) >= limit:
                        break
                    title = str(item.get("title", "")).strip()
                    abs_url = str(item.get("absolute_url", "")).strip()
                    if not title or not abs_url:
                        continue

                    loc = str((item.get("location") or {}).get("name") or "Global").strip()
                    desc = _strip_html(item.get("content", ""))

                    if q_low and q_low not in title.lower() and q_low not in desc.lower() and q_low not in display_name.lower() and q_low not in loc.lower():
                        continue

                    updated = item.get("updated_at")
                    posted_at = None
                    if updated:
                        try:
                            posted_at = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                            if posted_at.tzinfo is None:
                                posted_at = posted_at.replace(tzinfo=timezone.utc)
                        except ValueError:
                            posted_at = None

                    tl = title.lower()
                    is_remote = "remote" in loc.lower() or "remote" in tl or "anywhere" in loc.lower()
                    emp_type = "internship" if "intern" in tl else ("contract" if "contract" in tl else "full_time")
                    exp_level = (
                        "intern" if "intern" in tl
                        else "senior" if any(k in tl for k in ("senior", "staff", "principal", "lead", "director", "manager"))
                        else "entry" if any(k in tl for k in ("junior", "entry", "new grad", "graduate", "associate"))
                        else "mid"
                    )

                    results.append(
                        NormalizedJob(
                            source_platform=self.name,
                            external_id=f"{slug}:{item.get('id', '')}",
                            title=title,
                            company=display_name,
                            description=desc[:6000] if desc else f"Official role at {display_name} ({loc}). View full details on the employer portal.",
                            location=loc[:160],
                            is_remote=is_remote,
                            employment_type=emp_type,
                            experience_level=exp_level,
                            application_url=abs_url,
                            posted_at=posted_at,
                            is_simulated=False,
                        )
                    )
                    company_added += 1

        return results
