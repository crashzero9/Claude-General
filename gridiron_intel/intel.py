"""Per-player sub-agents that fan out stats, news, injuries, rankings, and matchup."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from . import news as news_mod
from .rankings import match_fp


AgentFn = Callable[[], dict[str, Any]]


def _safe(name: str, fn: AgentFn) -> dict[str, Any]:
    try:
        payload = fn()
        return {"agent": name, "ok": True, **payload}
    except Exception as exc:
        return {"agent": name, "ok": False, "error": str(exc)}


def run_player_agents(
    *,
    player: dict[str, Any],
    espn_request: Any,
    fp_board: dict[str, Any] | None,
    compare_pool: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Each agent returns a named slice; the scout agent synthesizes the dossier."""

    def stats_agent() -> dict[str, Any]:
        return {
            "projected": player.get("projected"),
            "projected_avg": player.get("projected_avg"),
            "vbd": player.get("vbd"),
            "percent_owned": player.get("percent_owned"),
            "percent_started": player.get("percent_started"),
            "position": player.get("position"),
            "team": player.get("team"),
        }

    def ranking_agent() -> dict[str, Any]:
        fp = match_fp(fp_board, player.get("name"), player.get("team"), player.get("position")) if fp_board else None
        return {
            "ecr": (fp or {}).get("ecr") or player.get("ecr"),
            "tier": (fp or {}).get("tier") or player.get("tier"),
            "best": (fp or {}).get("best"),
            "worst": (fp or {}).get("worst"),
            "std": (fp or {}).get("std"),
            "pos_rank": (fp or {}).get("pos_rank") or player.get("pos_rank"),
            "consensus_rank": player.get("consensus_rank"),
            "fp_url": (fp or {}).get("url"),
        }

    def injury_agent() -> dict[str, Any]:
        hits = news_mod.injuries_for_name(player.get("name") or "")
        return {
            "espn_status": player.get("injury_status"),
            "injured": player.get("injured"),
            "report": hits[:5],
        }

    def news_agent() -> dict[str, Any]:
        items = []
        pid = player.get("player_id")
        if pid and espn_request is not None:
            items = news_mod.player_news(espn_request, int(pid))
        return {"items": items}

    def matchup_agent() -> dict[str, Any]:
        return {
            "opponent": player.get("opponent"),
            "sos_playoff": player.get("sos_playoff"),
            "bye": player.get("bye"),
            "schedule": player.get("schedule") or [],
        }

    def compare_agent() -> dict[str, Any]:
        pool = compare_pool or []
        pos = player.get("position")
        peers = [
            p
            for p in pool
            if p.get("position") == pos and p.get("player_id") != player.get("player_id")
        ]
        peers.sort(key=lambda p: float(p.get("consensus_rank") or 999))
        return {"peers": peers[:6]}

    jobs = {
        "stats": stats_agent,
        "rankings": ranking_agent,
        "injury": injury_agent,
        "news": news_agent,
        "matchup": matchup_agent,
        "compare": compare_agent,
    }
    results: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_safe, name, fn): name for name, fn in jobs.items()}
        for fut in as_completed(futures):
            payload = fut.result()
            results[payload["agent"]] = payload

    scout = _scout_brief(player, results)
    return {"player": player, "agents": results, "brief": scout}


def _scout_brief(player: dict[str, Any], agents: dict[str, Any]) -> dict[str, Any]:
    ranking = agents.get("rankings") or {}
    injury = agents.get("injury") or {}
    stats = agents.get("stats") or {}
    headlines = []
    ecr = ranking.get("ecr")
    consensus = ranking.get("consensus_rank")
    if ecr and consensus:
        delta = float(consensus) - float(ecr)
        if delta >= 8:
            headlines.append(f"Market is drafting {player['name']} ~{int(delta)} slots later than FantasyPros ECR — value.")
        elif delta <= -8:
            headlines.append(f"ADP is ahead of ECR by ~{int(abs(delta))} — possible reach vs consensus.")
    status = (injury.get("espn_status") or "").upper()
    if status and status not in {"ACTIVE", ""}:
        headlines.append(f"Injury board: {status}.")
        if injury.get("report"):
            headlines.append(injury["report"][0].get("short") or injury["report"][0].get("long") or "")
    projected = stats.get("projected")
    if projected:
        headlines.append(f"ESPN projects {projected:.1f} season points in this league's scoring.")
    vbd = stats.get("vbd")
    if vbd is not None:
        headlines.append(f"Value over replacement: {vbd:+.1f}.")
    news_items = (agents.get("news") or {}).get("items") or []
    if news_items:
        headlines.append(news_items[0].get("headline") or "")
    headlines = [h for h in headlines if h]
    verdict = "Startable every week" if (vbd or 0) > 20 else "Solid depth / matchup play" if (vbd or 0) > 0 else "Replacement-level unless the board falls"
    if status in {"OUT", "IR"}:
        verdict = "Do not draft until the injury clears"
    return {
        "verdict": verdict,
        "headlines": headlines[:6],
        "sources": ["FantasyPros ECR", "ESPN projections", "ESPN news", "ESPN injury report"],
    }
