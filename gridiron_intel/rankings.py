"""FantasyPros expert consensus rankings (half-PPR / PPR / standard) plus ESPN blend."""

from __future__ import annotations

import time
from json import JSONDecoder
from typing import Any

import requests

from .names import fold, player_key

FP_URLS = {
    "HALF": "https://www.fantasypros.com/nfl/rankings/half-point-ppr-cheatsheets.php",
    "PPR": "https://www.fantasypros.com/nfl/rankings/ppr-cheatsheets.php",
    "STD": "https://www.fantasypros.com/nfl/rankings/consensus-cheatsheets.php",
}

HEADERS = {
    "User-Agent": "GridironIntel/1.0 (personal fantasy assistant; +https://github.com/crashzero9/Claude-General)"
}

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
TTL_SECONDS = 15 * 60


def scoring_to_fp_key(reception_points: float) -> str:
    if reception_points >= 0.9:
        return "PPR"
    if reception_points >= 0.4:
        return "HALF"
    return "STD"


def _parse_ecr(html: str) -> dict[str, Any]:
    marker = "var ecrData = "
    idx = html.find(marker)
    if idx < 0:
        raise RuntimeError("FantasyPros page did not include ecrData")
    obj, _end = JSONDecoder().raw_decode(html[idx + len(marker) :])
    return obj


def fetch_fantasypros(scoring: str = "HALF") -> dict[str, Any]:
    key = scoring if scoring in FP_URLS else "HALF"
    now = time.time()
    cached = _CACHE.get(key)
    if cached and now - cached[0] < TTL_SECONDS:
        return cached[1]
    url = FP_URLS[key]
    response = requests.get(url, timeout=30, headers=HEADERS)
    response.raise_for_status()
    raw = _parse_ecr(response.text)
    players = []
    by_key: dict[str, dict[str, Any]] = {}
    by_name: dict[str, dict[str, Any]] = {}
    for row in raw.get("players") or []:
        item = {
            "source": "fantasypros",
            "fp_id": row.get("player_id"),
            "name": row.get("player_name"),
            "team": row.get("player_team_id"),
            "position": row.get("player_position_id"),
            "ecr": _to_float(row.get("rank_ecr")),
            "best": _to_float(row.get("rank_min")),
            "worst": _to_float(row.get("rank_max")),
            "avg": _to_float(row.get("rank_ave")),
            "std": _to_float(row.get("rank_std")),
            "pos_rank": row.get("pos_rank"),
            "tier": row.get("tier"),
            "bye": row.get("player_bye_week"),
            "ecr_delta": _to_float(row.get("player_ecr_delta")),
            "owned_avg": _to_float(row.get("player_owned_avg")),
            "url": "https://www.fantasypros.com" + str(row.get("player_page_url") or ""),
        }
        players.append(item)
        by_key[player_key(item["name"], item["team"], item["position"])] = item
        by_name.setdefault(fold(item["name"]), item)
    payload = {
        "scoring": raw.get("scoring") or key,
        "type": raw.get("type"),
        "year": raw.get("year"),
        "last_updated": raw.get("last_updated"),
        "total_experts": raw.get("total_experts"),
        "players": players,
        "by_key": by_key,
        "by_name": by_name,
    }
    _CACHE[key] = (now, payload)
    return payload


def match_fp(fp: dict[str, Any], name: str, team: str, position: str) -> dict[str, Any] | None:
    direct = fp["by_key"].get(player_key(name, team, position))
    if direct:
        return direct
    return fp["by_name"].get(fold(name))


def blend_rank(fp_ecr: float | None, espn_proj_rank: float | None, espn_own_rank: float | None) -> float | None:
    """FantasyPros is the baseline (50%), ESPN projection rank 30%, ownership 20%."""
    parts: list[tuple[float, float]] = []
    if fp_ecr:
        parts.append((fp_ecr, 0.50))
    if espn_proj_rank:
        parts.append((espn_proj_rank, 0.30))
    if espn_own_rank:
        parts.append((espn_own_rank, 0.20))
    if not parts:
        return None
    weight = sum(w for _v, w in parts)
    return round(sum(v * w for v, w in parts) / weight, 2)


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
