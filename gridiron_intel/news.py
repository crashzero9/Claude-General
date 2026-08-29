"""ESPN NFL news, player news, and injury reports."""

from __future__ import annotations

import time
from typing import Any

import requests

HEADERS = {"User-Agent": "GridironIntel/1.0"}
NEWS_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/news"
INJURY_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries"

_CACHE: dict[str, tuple[float, Any]] = {}


def _cached(key: str, ttl: float, loader):
    now = time.time()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    value = loader()
    _CACHE[key] = (now, value)
    return value


def league_news(limit: int = 25) -> list[dict[str, Any]]:
    def load():
        response = requests.get(NEWS_URL, params={"limit": limit}, timeout=20, headers=HEADERS)
        response.raise_for_status()
        articles = response.json().get("articles") or []
        out = []
        for article in articles:
            out.append(
                {
                    "id": article.get("id"),
                    "headline": article.get("headline"),
                    "description": article.get("description"),
                    "published": article.get("published"),
                    "byline": article.get("byline"),
                    "url": ((article.get("links") or {}).get("web") or {}).get("href"),
                    "premium": bool(article.get("premium")),
                }
            )
        return out

    return _cached(f"news:{limit}", 120, load)


def injury_report() -> list[dict[str, Any]]:
    def load():
        response = requests.get(INJURY_URL, timeout=30, headers=HEADERS)
        response.raise_for_status()
        payload = response.json()
        rows = []
        for team in payload.get("injuries") or []:
            team_name = team.get("displayName")
            for item in team.get("injuries") or []:
                athlete = item.get("athlete") or {}
                rows.append(
                    {
                        "team": team_name,
                        "player": athlete.get("displayName") or item.get("displayName"),
                        "player_id": athlete.get("id"),
                        "position": (athlete.get("position") or {}).get("abbreviation"),
                        "status": item.get("status"),
                        "short": item.get("shortComment"),
                        "long": item.get("longComment"),
                        "date": item.get("date"),
                        "type": (item.get("type") or {}).get("description")
                        or (item.get("details") or {}).get("type"),
                    }
                )
        return rows

    return _cached("injuries", 180, load)


def injuries_for_name(name: str) -> list[dict[str, Any]]:
    needle = (name or "").lower()
    if not needle:
        return []
    return [row for row in injury_report() if needle in (row.get("player") or "").lower()]


def player_news(espn_request: Any, player_id: int, limit: int = 8) -> list[dict[str, Any]]:
    def load():
        raw = espn_request.get_player_news(player_id) or {}
        feed = (raw.get("news") or {}).get("feed") or raw.get("feed") or []
        items = []
        for article in feed[:limit]:
            items.append(
                {
                    "headline": article.get("headline") or article.get("title"),
                    "description": article.get("description"),
                    "published": article.get("published") or article.get("lastModified"),
                    "url": ((article.get("links") or {}).get("web") or {}).get("href"),
                    "premium": bool(article.get("premium")),
                    "type": article.get("type"),
                }
            )
        return items

    try:
        return _cached(f"pnews:{player_id}:{limit}", 180, load)
    except Exception:
        return []
