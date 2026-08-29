"""Orchestrates ESPN, FantasyPros, intel agents, and local strategy."""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from espn_ffl.client import EspnFantasyClient
from espn_ffl.config import EspnConfig, load_config
from espn_ffl.errors import EspnConfigError, EspnConnectionError

from . import news as news_mod
from . import writes
from .intel import run_player_agents
from .names import fold
from .rankings import blend_rank, fetch_fantasypros, match_fp, scoring_to_fp_key
from .recommend import (
    attach_vbd,
    playoff_odds,
    reception_points,
    roster_need,
    score_pick,
    scoring_label,
    snake_overalls,
)
from .store import GridironStore

POOL_SIZE = 350
CACHE_TTL = 20.0
DRAFT_TTL = 3.0


def _iso(ms: int | None) -> str | None:
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


class GridironService:
    def __init__(self, config: EspnConfig | None = None, store: GridironStore | None = None) -> None:
        self.config = config or load_config()
        self.store = store or GridironStore()
        self.client = EspnFantasyClient(self.config)
        self._cache: dict[str, tuple[float, Any]] = {}
        self.local_agent_home = _discover_local_agent()

    def _ttl(self, live_draft: bool = False) -> float:
        return DRAFT_TTL if live_draft else CACHE_TTL

    def _get(self, key: str, ttl: float, loader):
        now = time.time()
        hit = self._cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
        value = loader()
        self._cache[key] = (now, value)
        return value

    def invalidate(self) -> None:
        self._cache.clear()
        self.client._league = None  # noqa: SLF001 — force ESPN reconnect

    def league(self):
        return self.client.league

    def connection(self) -> dict[str, Any]:
        snap = self.client.snapshot()
        return {
            **snap.to_dict(),
            "config": self.config.redacted(),
            "local_agent": self.local_agent_home,
        }

    def league_overview(self) -> dict[str, Any]:
        return self._get("overview", CACHE_TTL, self._league_overview)

    def _league_overview(self) -> dict[str, Any]:
        league = self.league()
        settings = league.settings
        rec = reception_points(getattr(settings, "scoring_format", None))
        raw = league.espn_request.league_get(params={"view": ["mSettings", "mDraftDetail"]})
        draft_settings = (raw.get("settings") or {}).get("draftSettings") or {}
        acq = (raw.get("settings") or {}).get("acquisitionSettings") or {}
        draft_detail = raw.get("draftDetail") or {}
        pick_order = draft_settings.get("pickOrder") or []
        my_index = None
        if self.config.team_id is not None and self.config.team_id in pick_order:
            my_index = pick_order.index(self.config.team_id)
        rounds = 16
        my_overalls = (
            snake_overalls(my_index, len(pick_order) or settings.team_count, rounds)
            if my_index is not None
            else []
        )
        slots = getattr(settings, "position_slot_counts", {}) or {}
        teams = []
        for team in league.teams:
            teams.append(
                {
                    "team_id": team.team_id,
                    "name": team.team_name,
                    "abbrev": getattr(team, "team_abbrev", ""),
                    "wins": team.wins,
                    "losses": team.losses,
                    "ties": team.ties,
                    "points_for": round(float(team.points_for or 0), 2),
                    "points_against": round(float(team.points_against or 0), 2),
                    "standing": int(team.final_standing or team.standing or 0),
                    "projected_ppg": _team_ppg(team),
                    "roster_size": len(getattr(team, "roster", []) or []),
                    "is_mine": team.team_id == self.config.team_id,
                }
            )
        remaining_weeks = max(1, int(getattr(settings, "reg_season_count", 14) or 14) - int(league.current_week or 0))
        odds = playoff_odds(teams, int(getattr(settings, "playoff_team_count", 4) or 4), remaining_weeks)
        odds_map = {row["team_id"]: row for row in odds}
        for team in teams:
            team["playoff_odds"] = (odds_map.get(team["team_id"]) or {}).get("playoff_odds")
        return {
            "league_id": league.league_id,
            "year": league.year,
            "name": settings.name,
            "current_week": league.current_week,
            "nfl_week": league.nfl_week,
            "scoring": {
                "type": getattr(settings, "scoring_type", None),
                "reception_points": rec,
                "label": scoring_label(rec),
                "format": getattr(settings, "scoring_format", []),
            },
            "roster_slots": slots,
            "playoff_teams": getattr(settings, "playoff_team_count", None),
            "reg_season_weeks": getattr(settings, "reg_season_count", None),
            "faab": bool(getattr(settings, "faab", False)),
            "acquisition": {
                "type": acq.get("acquisitionType"),
                "budget": acq.get("acquisitionBudget"),
                "using_faab": acq.get("isUsingAcquisitionBudget"),
                "waiver_hours": acq.get("waiverHours"),
                "waiver_reset": acq.get("waiverOrderReset"),
                "process_days": acq.get("waiverProcessDays"),
                "process_hour": acq.get("waiverProcessHour"),
            },
            "draft": {
                "type": draft_settings.get("type"),
                "date": _iso(draft_settings.get("date")),
                "available": _iso(draft_settings.get("availableDate")),
                "seconds_per_pick": draft_settings.get("timePerSelection"),
                "pick_order": pick_order,
                "my_slot": None if my_index is None else my_index + 1,
                "my_overalls": my_overalls,
                "drafted": draft_detail.get("drafted"),
                "in_progress": draft_detail.get("inProgress"),
                "pick_slots": len(draft_detail.get("picks") or []),
            },
            "my_team_id": self.config.team_id,
            "teams": sorted(teams, key=lambda t: (t["standing"] or 99, t["name"])),
            "authenticated": self.config.authenticated,
            "local_agent": self.local_agent_home,
        }

    def player_pool(self, size: int = POOL_SIZE) -> list[dict[str, Any]]:
        live = False
        try:
            raw = self.league().espn_request.get_league_draft()
            live = bool((raw.get("draftDetail") or {}).get("inProgress"))
        except Exception:
            live = False

        def load():
            league = self.league()
            rec = reception_points(getattr(league.settings, "scoring_format", None))
            fp_key = scoring_to_fp_key(rec)
            try:
                fp = fetch_fantasypros(fp_key)
            except Exception:
                fp = {"players": [], "by_key": {}, "by_name": {}, "scoring": fp_key}
            week = league.current_week or 0
            players = league.free_agents(week=week, size=size)
            drafted_ids = self._drafted_ids()
            rows = []
            for player in players:
                rows.append(self._player_dict(player, fp, drafted_ids))
            proj_sorted = sorted(rows, key=lambda p: float(p.get("projected") or 0), reverse=True)
            for idx, player in enumerate(proj_sorted, start=1):
                player["espn_proj_rank"] = idx
            own_sorted = sorted(rows, key=lambda p: float(p.get("percent_owned") or 0), reverse=True)
            for idx, player in enumerate(own_sorted, start=1):
                player["espn_own_rank"] = idx
            for player in rows:
                player["consensus_rank"] = blend_rank(
                    player.get("ecr"),
                    player.get("espn_proj_rank"),
                    player.get("espn_own_rank"),
                )
            attach_vbd(rows, league.settings.team_count, league.settings.position_slot_counts or {})
            rows.sort(key=lambda p: (p.get("consensus_rank") is None, p.get("consensus_rank") or 999))
            for idx, player in enumerate(rows, start=1):
                player["board_rank"] = idx
            return rows

        return self._get(f"pool:{size}", self._ttl(live), load)

    def _drafted_ids(self) -> set[int]:
        raw = self.league().espn_request.get_league_draft()
        ids = set()
        for pick in (raw.get("draftDetail") or {}).get("picks") or []:
            pid = pick.get("playerId")
            if pid and int(pid) > 0:
                ids.add(int(pid))
        return ids

    def _player_dict(self, player: Any, fp: dict[str, Any], drafted_ids: set[int]) -> dict[str, Any]:
        fp_row = match_fp(fp, player.name, getattr(player, "proTeam", ""), getattr(player, "position", ""))
        schedule = []
        raw_sched = getattr(player, "schedule", None) or {}
        playoff_ranks: list[float] = []
        for week, info in list(raw_sched.items())[:18]:
            if not isinstance(info, dict):
                continue
            schedule.append({"week": week, "opp": info.get("team")})
        sos = getattr(player, "pro_pos_rank", 0) or 0
        bye = (fp_row or {}).get("bye")
        pid = int(player.playerId)
        return {
            "player_id": pid,
            "name": player.name,
            "position": player.position,
            "team": player.proTeam,
            "injury_status": player.injuryStatus,
            "injured": bool(getattr(player, "injured", False)),
            "percent_owned": getattr(player, "percent_owned", None),
            "percent_started": getattr(player, "percent_started", None),
            "projected": getattr(player, "projected_total_points", None) or getattr(player, "projected_points", None),
            "projected_avg": getattr(player, "projected_avg_points", None),
            "points": getattr(player, "total_points", None),
            "opponent": getattr(player, "pro_opponent", None),
            "sos": sos,
            "sos_playoff": sos,
            "on_bye": bool(getattr(player, "on_bye_week", False)),
            "lineup_slot": getattr(player, "lineupSlot", None) or getattr(player, "slot_position", None),
            "on_team_id": getattr(player, "onTeamId", 0),
            "drafted": pid in drafted_ids,
            "ecr": (fp_row or {}).get("ecr"),
            "tier": (fp_row or {}).get("tier"),
            "pos_rank": (fp_row or {}).get("pos_rank"),
            "fp_best": (fp_row or {}).get("best"),
            "fp_worst": (fp_row or {}).get("worst"),
            "fp_std": (fp_row or {}).get("std"),
            "fp_url": (fp_row or {}).get("url"),
            "bye": bye,
            "schedule": schedule,
            "playoff_ranks": playoff_ranks,
        }

    def board(self, position: str | None = None, available_only: bool = True) -> dict[str, Any]:
        pool = self.player_pool()
        watches = {int(w["player_id"]) for w in self.store.list_watches()}
        for player in pool:
            player["watched"] = player["player_id"] in watches
        rows = pool
        if available_only:
            rows = [p for p in rows if not p.get("drafted")]
        if position and position != "ALL":
            rows = [p for p in rows if p.get("position") == position]
        fp_meta = {}
        try:
            rec = reception_points(getattr(self.league().settings, "scoring_format", None))
            fp = fetch_fantasypros(scoring_to_fp_key(rec))
            fp_meta = {
                "scoring": fp.get("scoring"),
                "last_updated": fp.get("last_updated"),
                "total_experts": fp.get("total_experts"),
                "type": fp.get("type"),
            }
        except Exception as exc:
            fp_meta = {"error": str(exc)}
        return {"players": rows, "fantasypros": fp_meta, "count": len(rows)}

    def draft_state(self) -> dict[str, Any]:
        overview = self.league_overview()
        raw = self.league().espn_request.get_league_draft()
        detail = raw.get("draftDetail") or {}
        picks_raw = detail.get("picks") or []
        id_to_name = {}
        try:
            id_to_name = {
                key: value
                for key, value in self.league().player_map.items()
                if isinstance(key, int)
            }
        except Exception:
            id_to_name = {}
        teams = {t.team_id: t.team_name for t in self.league().teams}
        picks = []
        drafted = []
        for pick in picks_raw:
            pid = pick.get("playerId") or 0
            overall = pick.get("overallPickNumber") or pick.get("pickNumber")
            item = {
                "overall": overall,
                "round": pick.get("roundId"),
                "round_pick": pick.get("roundPickNumber"),
                "team_id": pick.get("teamId"),
                "team": teams.get(pick.get("teamId")),
                "player_id": pid if pid and pid > 0 else None,
                "player": id_to_name.get(pid) if pid and pid > 0 else None,
                "keeper": bool(pick.get("keeper")),
            }
            picks.append(item)
            if pid and pid > 0:
                drafted.append(item)
        on_clock = next((p for p in picks if not p["player_id"]), None)
        my_ids = set(overview["draft"]["my_overalls"] or [])
        my_picks = [p for p in drafted if p["team_id"] == self.config.team_id]
        remaining_mine = [n for n in overview["draft"]["my_overalls"] if n >= (on_clock["overall"] if on_clock else 1)]
        until = None
        if on_clock and remaining_mine:
            until = remaining_mine[0] - on_clock["overall"]
        recs = self.recommendations(limit=8)
        return {
            "overview": overview["draft"],
            "in_progress": bool(detail.get("inProgress")),
            "complete": bool(detail.get("drafted")),
            "on_clock": on_clock,
            "picks_until_mine": until,
            "my_picks": my_picks,
            "recent": drafted[-12:],
            "picks": picks,
            "recommendations": recs,
            "my_overalls": overview["draft"]["my_overalls"],
            "my_turn": bool(on_clock and on_clock["overall"] in my_ids),
        }

    def recommendations(self, limit: int = 8) -> dict[str, Any]:
        overview = self.league_overview()
        pool = [p for p in self.player_pool() if not p.get("drafted")]
        my_roster = self.my_roster()["players"]
        need = roster_need(my_roster, overview["roster_slots"])
        strategy = self.store.get_strategy()
        watches = {int(w["player_id"]) for w in self.store.list_watches()}
        raw = self.league().espn_request.get_league_draft()
        picks = (raw.get("draftDetail") or {}).get("picks") or []
        made = sum(1 for p in picks if p.get("playerId") and int(p.get("playerId") or 0) > 0)
        round_num = made // max(1, overview.get("teams") and len(overview["teams"]) or 10) + 1
        scored = []
        for player in pool:
            player = dict(player)
            player["pick_score"] = score_pick(player, need, round_num, strategy, watches)
            scored.append(player)
        scored.sort(key=lambda p: p["pick_score"], reverse=True)
        best = scored[:limit]
        why = []
        if best:
            top = best[0]
            why.append(
                f"{top['name']} leads on league-scoring VBD ({top.get('vbd')}) "
                f"with FantasyPros ECR {top.get('ecr')} in a {overview['scoring']['label']} league."
            )
            if need["remaining"].get(top.get("position")):
                why.append(f"You still need a starting {top.get('position')}.")
            if top.get("watched"):
                why.append("This player is on your watchlist.")
        return {
            "round": round_num,
            "need": need,
            "best": best,
            "why": why,
            "scoring": overview["scoring"]["label"],
            "waiver": overview["acquisition"]["type"],
        }

    def my_roster(self) -> dict[str, Any]:
        league = self.league()
        team = None
        if self.config.team_id is not None:
            team = next((t for t in league.teams if t.team_id == self.config.team_id), None)
        if team is None and league.teams:
            team = league.teams[0]
        if team is None:
            return {"team": None, "players": []}
        rec = reception_points(getattr(league.settings, "scoring_format", None))
        try:
            fp = fetch_fantasypros(scoring_to_fp_key(rec))
        except Exception:
            fp = {"by_key": {}, "by_name": {}}
        drafted = self._drafted_ids()
        players = [self._player_dict(p, fp, drafted) for p in team.roster]
        attach_vbd(players, league.settings.team_count, league.settings.position_slot_counts or {})
        return {
            "team": {
                "team_id": team.team_id,
                "name": team.team_name,
                "wins": team.wins,
                "losses": team.losses,
                "points_for": team.points_for,
            },
            "players": players,
            "need": roster_need(players, league.settings.position_slot_counts or {}),
        }

    def player_dossier(self, player_id: int) -> dict[str, Any]:
        pool = self.player_pool()
        player = next((p for p in pool if p["player_id"] == player_id), None)
        if player is None:
            info = self.league().player_info(playerId=player_id)
            rec = reception_points(getattr(self.league().settings, "scoring_format", None))
            try:
                fp = fetch_fantasypros(scoring_to_fp_key(rec))
            except Exception:
                fp = {"by_key": {}, "by_name": {}}
            player = self._player_dict(info, fp, self._drafted_ids())
        rec = reception_points(getattr(self.league().settings, "scoring_format", None))
        try:
            fp_board = fetch_fantasypros(scoring_to_fp_key(rec))
        except Exception:
            fp_board = None
        dossier = run_player_agents(
            player=player,
            espn_request=self.league().espn_request,
            fp_board=fp_board,
            compare_pool=pool,
        )
        dossier["note"] = self.store.get_note(player_id)
        dossier["watched"] = any(w["player_id"] == player_id for w in self.store.list_watches())
        return dossier

    def compare(self, player_ids: list[int]) -> dict[str, Any]:
        dossiers = [self.player_dossier(pid) for pid in player_ids[:4]]
        return {"players": dossiers}

    def news_hub(self) -> dict[str, Any]:
        return {
            "headlines": news_mod.league_news(30),
            "injuries": news_mod.injury_report()[:80],
        }

    def reports(self) -> dict[str, Any]:
        overview = self.league_overview()
        recs = self.recommendations(12)
        watches = self.store.list_watches()
        strategy = self.store.get_strategy()
        return {
            "league": overview["name"],
            "scoring": overview["scoring"],
            "draft": overview["draft"],
            "acquisition": overview["acquisition"],
            "playoff_odds": [
                {"name": t["name"], "odds": t["playoff_odds"], "mine": t["is_mine"]}
                for t in overview["teams"]
            ],
            "need": recs["need"],
            "targets": recs["best"][:10],
            "watches": watches,
            "strategy": strategy,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def toggle_watch(self, player_id: int, note: str = "", confirm_espn: bool = False) -> dict[str, Any]:
        existing = {w["player_id"] for w in self.store.list_watches()}
        pool = {p["player_id"]: p for p in self.player_pool()}
        player = pool.get(player_id) or {"player_id": player_id, "name": str(player_id), "position": "", "team": ""}
        watching = player_id not in existing
        local = None
        if watching:
            local = self.store.add_watch(
                player_id,
                player.get("name") or str(player_id),
                player.get("position") or "",
                player.get("team") or "",
                note,
            )
        else:
            self.store.remove_watch(player_id)
        espn = writes.set_watchlist(self.config, player_id, watching, confirm=confirm_espn)
        if watching and local and espn.get("espn_synced"):
            self.store.add_watch(
                player_id,
                player.get("name") or str(player_id),
                player.get("position") or "",
                player.get("team") or "",
                note,
                espn_synced=True,
            )
        return {"watching": watching, "local": local, "espn": espn, "watches": self.store.list_watches()}

    def save_strategy(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.store.save_strategy(payload)

    def waiver_board(self, position: str | None = None) -> dict[str, Any]:
        overview = self.league_overview()
        recs = self.recommendations(15)
        rows = recs["best"]
        if position and position != "ALL":
            rows = [p for p in rows if p.get("position") == position]
        return {
            "acquisition": overview["acquisition"],
            "need": recs["need"],
            "targets": rows,
            "note": "Pre-draft these are the same as draft targets. After kickoff they rank free agents vs your weakest starter.",
        }

    def apply_lineup(self, entries: list[dict[str, int]], confirm: bool = False) -> dict[str, Any]:
        if self.config.team_id is None:
            raise EspnConfigError("ESPN_TEAM_ID is required to set a lineup.")
        week = self.league().current_week or 1
        return writes.set_lineup(
            self.config,
            team_id=self.config.team_id,
            scoring_period=week,
            entries=entries,
            confirm=confirm,
        )

    def apply_transaction(self, body: dict[str, Any]) -> dict[str, Any]:
        if self.config.team_id is None:
            raise EspnConfigError("ESPN_TEAM_ID is required for ESPN transactions.")
        week = self.league().current_week or 1
        return writes.submit_transaction(
            self.config,
            team_id=self.config.team_id,
            scoring_period=int(body.get("scoring_period") or week),
            txn_type=str(body.get("type") or "WAIVER"),
            add_player_id=body.get("add_player_id"),
            drop_player_id=body.get("drop_player_id"),
            bid=body.get("bid"),
            confirm=bool(body.get("confirm")),
        )

    def ingest_draft_snapshot(self, drafted_ids: list[int]) -> dict[str, Any]:
        """Used by the Chrome extension during ESPN mocks — overlay drafted IDs on the board."""
        pool = self.player_pool()
        taken = {int(i) for i in drafted_ids}
        for player in pool:
            if player["player_id"] in taken:
                player["drafted"] = True
        self._cache["pool:350"] = (time.time(), pool)
        return self.recommendations(8)


def _team_ppg(team: Any) -> float:
    roster = getattr(team, "roster", None) or []
    if not roster:
        return 0.0
    starters = []
    for player in roster:
        slot = getattr(player, "lineupSlot", "") or getattr(player, "slot_position", "")
        if slot and slot not in {"BE", "IR"}:
            starters.append(float(getattr(player, "projected_avg_points", 0) or 0))
    if starters:
        return round(sum(starters), 2)
    return round(sum(float(getattr(p, "projected_avg_points", 0) or 0) for p in roster[:9]), 2)


def _discover_local_agent() -> str | None:
    env = os.environ.get("GRIDIRON_INTEL_HOME", "").strip()
    candidates = [
        env,
        "/home/omegasupreme/gridiron-intel",
        str(Path.home() / "gridiron-intel"),
        str(Path("/workspace") / ".." / "gridiron-intel"),
    ]
    for path in candidates:
        if path and Path(path).exists():
            return str(Path(path).resolve())
    return None
