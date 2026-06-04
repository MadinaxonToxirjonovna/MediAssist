"""News feed for the home page.

Pulls a small set of free RSS feeds (Uzbekistan + world) and caches the result
in memory for 10 minutes so we don't hammer the upstream services.

If `feedparser` is not installed, returns a small static fallback so the home
page is never empty.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/api/news", tags=["news"])

# Health / medicine / healthcare feeds only (no general country/city news).
# region: "world" (global health) | "uz" (local where available)
FEEDS = [
    ("WHO", "https://www.who.int/rss-feeds/news-english.xml", "world"),
    ("ScienceDaily Health", "https://www.sciencedaily.com/rss/health_medicine.xml", "world"),
    ("Medical News Today", "https://www.medicalnewstoday.com/rss", "world"),
    ("Harvard Health", "https://www.health.harvard.edu/blog/feed", "world"),
    ("NIH News", "https://www.nih.gov/news-events/news-releases/feed.xml", "world"),
    ("MedlinePlus", "https://medlineplus.gov/feeds/news_en.xml", "world"),
    # Uzbekistan health ministry (kept; filtered to health keywords below).
    ("Gazeta.uz Salomatlik", "https://www.gazeta.uz/oz/rss/", "uz"),
]

# When a feed is general (e.g. Gazeta.uz), keep only health-related items.
_HEALTH_KEYWORDS = [
    "health", "medic", "disease", "hospital", "doctor", "vaccine", "virus",
    "covid", "cancer", "diabet", "heart", "mental", "nutrition", "clinic",
    "salomatlik", "kasallik", "shifokor", "tibbiyot", "emlash", "dori",
    "sog'liq", "yurak", "diabet", "virus", "kasalxona",
]

_CACHE: dict[str, Any] = {"items": [], "ts": 0.0}
_TTL_SECONDS = 600  # 10 minutes


def _fallback_items() -> list[dict[str, Any]]:
    return [
        {
            "title": "WHO — Health topics & latest news",
            "source": "WHO",
            "url": "https://www.who.int/news",
            "published": "",
            "summary": "Global health updates (offline fallback — no internet detected).",
            "region": "world",
        },
        {
            "title": "Sog'liqni saqlash vazirligi",
            "source": "SSV.uz",
            "url": "https://ssv.uz",
            "published": "",
            "summary": "O'zbekiston sog'liqni saqlash yangiliklari (oflayn rejim).",
            "region": "uz",
        },
        {
            "title": "MedlinePlus — Health news for consumers",
            "source": "MedlinePlus",
            "url": "https://medlineplus.gov/healthnews.html",
            "published": "",
            "summary": "Trusted consumer health information (offline fallback).",
            "region": "world",
        },
    ]


def _fetch_feed(label: str, url: str, region: str) -> list[dict[str, Any]]:
    try:
        import feedparser  # type: ignore
    except ImportError:
        return []
    try:
        parsed = feedparser.parse(url)
    except Exception:  # noqa: BLE001
        return []
    items = []
    for entry in parsed.entries[:10]:
        title = getattr(entry, "title", "")
        summary = getattr(entry, "summary", "")
        # For local/general feeds, keep only health-related stories.
        if region == "uz":
            blob = f"{title} {summary}".lower()
            if not any(k in blob for k in _HEALTH_KEYWORDS):
                continue
        items.append(
            {
                "title": title,
                "source": label,
                "url": getattr(entry, "link", ""),
                "published": getattr(entry, "published", ""),
                "summary": summary[:300],
                "region": region,
            }
        )
    return items


@router.get("")
def news(limit: int = 20):
    if _CACHE["items"] and (time.time() - _CACHE["ts"] < _TTL_SECONDS):
        return _CACHE["items"][:limit]

    aggregated: list[dict[str, Any]] = []
    for label, url, region in FEEDS:
        aggregated.extend(_fetch_feed(label, url, region))

    if not aggregated:
        aggregated = _fallback_items()

    _CACHE["items"] = aggregated
    _CACHE["ts"] = time.time()
    return aggregated[:limit]
