from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote_plus

import httpx

from app.core.config import get_settings


class YouTubeProvider:
    SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"

    def search_videos(
        self,
        skill_name: str,
        level: str = "beginner",
        language: str = "English",
        max_results: int = 8,
    ) -> dict:
        settings = get_settings()
        query = f"{skill_name} {level} tutorial {language}".strip()

        if not settings.youtube_configured:
            # Honest fallback: returns YouTube search deep links labelled clearly as not live API results
            encoded = quote_plus(query)
            return {
                "configured": False,
                "is_simulated": True,
                "source": "youtube_search_fallback",
                "query": query,
                "message": "YOUTUBE_API_KEY is not configured. Showing direct YouTube search links instead of live YouTube Data API results.",
                "items": [
                    {
                        "external_id": f"yt-search-{skill_name.lower().replace(' ', '-')}-{level}",
                        "title": f"{skill_name} — {level.title()} Tutorial ({language})",
                        "provider": "YouTube",
                        "resource_type": "youtube_video",
                        "instructor": None,
                        "description": f"Open official YouTube search results for '{query}'. Add YOUTUBE_API_KEY in backend .env for ranked live video metadata.",
                        "difficulty": level,
                        "duration_hours": None,
                        "language": language,
                        "is_free": True,
                        "price": 0.0,
                        "currency": "INR",
                        "rating": None,
                        "rating_count": None,
                        "has_certificate": False,
                        "url": f"https://www.youtube.com/results?search_query={encoded}",
                        "thumbnail_url": None,
                        "is_simulated": True,
                        "published_at": None,
                    },
                    {
                        "external_id": f"yt-playlist-{skill_name.lower().replace(' ', '-')}",
                        "title": f"{skill_name} — Full Course Playlist ({language})",
                        "provider": "YouTube",
                        "resource_type": "youtube_playlist",
                        "instructor": None,
                        "description": f"Open YouTube playlist search for '{skill_name} full course playlist {language}'.",
                        "difficulty": level,
                        "duration_hours": None,
                        "language": language,
                        "is_free": True,
                        "price": 0.0,
                        "currency": "INR",
                        "rating": None,
                        "rating_count": None,
                        "has_certificate": False,
                        "url": f"https://www.youtube.com/results?search_query={quote_plus(skill_name + ' full course playlist ' + language)}",
                        "thumbnail_url": None,
                        "is_simulated": True,
                        "published_at": None,
                    },
                ],
            }

        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": min(max_results, 15),
            "relevanceLanguage": language[:2].lower(),
            "safeSearch": "strict",
            "key": settings.youtube_api_key,
        }
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(self.SEARCH_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        seen_ids: set[str] = set()
        items: list[dict] = []
        for entry in payload.get("items", []):
            vid_id = (entry.get("id") or {}).get("videoId")
            if not vid_id or vid_id in seen_ids:
                continue
            seen_ids.add(vid_id)
            snip = entry.get("snippet") or {}
            pub = None
            if snip.get("publishedAt"):
                try:
                    pub = datetime.fromisoformat(snip["publishedAt"].replace("Z", "+00:00"))
                    if pub.tzinfo is None:
                        pub = pub.replace(tzinfo=timezone.utc)
                except ValueError:
                    pub = None
            thumbs = snip.get("thumbnails") or {}
            thumb_url = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
            items.append(
                {
                    "external_id": vid_id,
                    "title": snip.get("title", "YouTube Tutorial"),
                    "provider": snip.get("channelTitle", "YouTube"),
                    "resource_type": "youtube_video",
                    "instructor": snip.get("channelTitle"),
                    "description": snip.get("description", ""),
                    "difficulty": level,
                    "duration_hours": None,
                    "language": language,
                    "is_free": True,
                    "price": 0.0,
                    "currency": "INR",
                    "rating": None,
                    "rating_count": None,
                    "has_certificate": False,
                    "url": f"https://www.youtube.com/watch?v={vid_id}",
                    "thumbnail_url": thumb_url,
                    "is_simulated": False,
                    "published_at": pub.isoformat() if pub else None,
                }
            )
        return {
            "configured": True,
            "is_simulated": False,
            "source": "youtube_data_api_v3",
            "query": query,
            "message": None,
            "items": items,
        }
