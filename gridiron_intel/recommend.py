"""League-aware recommendations: VBD, roster need, SOS, playoff odds."""

from __future__ import annotations

import random
from typing import Any

STARTER_SLOTS = ("QB", "RB", "WR", "TE", "RB/WR/TE", "D/ST", "K")
FLEX_ELIGIBLE = {"RB", "WR", "TE"}
STREAMING = {"QB", "K", "D/ST"}


def reception_points(scoring_format: list[dict[str, Any]] | None) -> float:
    for item in scoring_format or []:
        abbr = str(item.get("abbr") or "").upper()
        label = str(item.get("label") or "").lower()
        if abbr == "REC" or "each reception" in label:
            try:
                return float(item.get("points") or 0)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def scoring_label(points: float) -> str:
    if points >= 0.9:
        return "PPR"
    if points >= 0.4:
        return "Half-PPR"
    return "Standard"


def replacement_ranks(team_count: int, slots: dict[str, int]) -> dict[str, int]:
    rb = max(1, slots.get("RB", 2)) * team_count
    wr = max(1, slots.get("WR", 2)) * team_count
    te = max(1, slots.get("TE", 1)) * team_count
    flex = slots.get("RB/WR/TE", 0) * team_count
    return {
        "QB": max(team_count, slots.get("QB", 1) * team_count + 2),
        "RB": rb + max(flex // 2, team_count),
        "WR": wr + max(flex // 2, team_count),
        "TE": te + max(team_count // 2, 2),
        "K": team_count,
        "D/ST": team_count,
    }


def attach_vbd(players: list[dict[str, Any]], team_count: int, slots: dict[str, int]) -> list[dict[str, Any]]:
    ranked: dict[str, list[dict[str, Any]]] = {}
    for player in players:
        ranked.setdefault(player.get("position") or "", []).append(player)
    for group in ranked.values():
        group.sort(key=lambda p: float(p.get("projected") or 0), reverse=True)
    replacements = replacement_ranks(team_count, slots)
    floors: dict[str, float] = {}
    for pos, group in ranked.items():
        idx = min(len(group) - 1, replacements.get(pos, team_count) - 1)
        floors[pos] = float(group[idx].get("projected") or 0) if group and idx >= 0 else 0.0
    for player in players:
        pos = player.get("position") or ""
        projected = float(player.get("projected") or 0)
        player["vbd"] = round(projected - floors.get(pos, 0.0), 2)
        player["replacement"] = floors.get(pos, 0.0)
    return players


def roster_need(roster: list[dict[str, Any]], slots: dict[str, int]) -> dict[str, Any]:
    counts = {"QB": 0, "RB": 0, "WR": 0, "TE": 0, "K": 0, "D/ST": 0}
    for player in roster:
        pos = player.get("position")
        if pos in counts:
            counts[pos] += 1
    starters = {
        "QB": slots.get("QB", 1),
        "RB": slots.get("RB", 2),
        "WR": slots.get("WR", 2),
        "TE": slots.get("TE", 1),
        "K": slots.get("K", 1),
        "D/ST": slots.get("D/ST", 1),
    }
    flex = slots.get("RB/WR/TE", 0)
    remaining = {pos: max(0, need - counts[pos]) for pos, need in starters.items()}
    flex_filled = max(0, (counts["RB"] - starters["RB"]) + (counts["WR"] - starters["WR"]) + (counts["TE"] - starters["TE"]))
    remaining["FLEX"] = max(0, flex - flex_filled)
    return {"counts": counts, "starters": starters, "remaining": remaining, "flex": flex}


def need_bonus(position: str, need: dict[str, Any], round_num: int, strategy: dict[str, Any]) -> float:
    remaining = need["remaining"]
    if position in STREAMING and round_num < int(strategy.get("k_dst_round_floor", 13) if position in {"K", "D/ST"} else strategy.get("qb_round_floor", 6)):
        return -18.0 if position in {"K", "D/ST"} else -6.0
    if remaining.get(position, 0) > 0:
        return 8.0 + 4.0 * remaining[position]
    if position in FLEX_ELIGIBLE and remaining.get("FLEX", 0) > 0:
        return 4.0
    if remaining.get(position, 0) == 0 and need["counts"].get(position, 0) >= need["starters"].get(position, 0) + 2:
        return -3.0
    return 0.0


def score_pick(
    player: dict[str, Any],
    need: dict[str, Any],
    round_num: int,
    strategy: dict[str, Any],
    watches: set[int],
) -> float:
    vbd = float(player.get("vbd") or 0)
    consensus = float(player.get("consensus_rank") or 999)
    adp_edge = max(0.0, (consensus - float(player.get("ecr") or consensus))) * 0.15
    bonus = need_bonus(player.get("position") or "", need, round_num, strategy)
    watch = 3.0 if player.get("player_id") in watches else 0.0
    injury_penalty = 0.0
    status = (player.get("injury_status") or "").upper()
    if status in {"OUT", "IR", "DOUBTFUL"}:
        injury_penalty = -25.0
    elif status in {"QUESTIONABLE"}:
        injury_penalty = -4.0
    sos = float(player.get("sos_playoff") or 0)
    sos_tilt = max(-3.0, min(3.0, (16 - sos) * 0.25)) if sos else 0.0
    return round(vbd + bonus + watch + adp_edge + sos_tilt + injury_penalty, 2)


def picks_until_next(overall_on_clock: int, my_overalls: list[int]) -> int | None:
    upcoming = [pick for pick in my_overalls if pick >= overall_on_clock]
    if not upcoming:
        return None
    return upcoming[0] - overall_on_clock


def snake_overalls(pick_index: int, teams: int, rounds: int) -> list[int]:
    overalls = []
    for rnd in range(1, rounds + 1):
        if rnd % 2 == 1:
            slot = pick_index
        else:
            slot = teams - 1 - pick_index
        overalls.append((rnd - 1) * teams + slot + 1)
    return overalls


def playoff_odds(
    teams: list[dict[str, Any]],
    playoff_spots: int,
    remaining_weeks: int,
    sims: int = 400,
) -> list[dict[str, Any]]:
    """Monte Carlo remaining H2H season from current records + projected PPG."""
    if not teams:
        return []
    n = len(teams)
    spots = min(playoff_spots, n)
    wins = [float(t.get("wins") or 0) for t in teams]
    pf = [float(t.get("points_for") or 0) for t in teams]
    ppg = []
    for team in teams:
        proj = float(team.get("projected_ppg") or 0)
        if proj <= 0:
            proj = 105.0
        ppg.append(proj)
    made = [0] * n
    rng = random.Random(42)
    weeks = max(1, remaining_weeks)
    for _ in range(sims):
        sim_w = wins[:]
        sim_pf = pf[:]
        for week in range(weeks):
            order = list(range(n))
            rng.shuffle(order)
            paired = order if n % 2 == 0 else order[:-1]
            for i in range(0, len(paired), 2):
                a, b = paired[i], paired[i + 1]
                sa = rng.gauss(ppg[a], 18.0)
                sb = rng.gauss(ppg[b], 18.0)
                sim_pf[a] += sa
                sim_pf[b] += sb
                if sa > sb:
                    sim_w[a] += 1
                elif sb > sa:
                    sim_w[b] += 1
                else:
                    sim_w[a] += 0.5
                    sim_w[b] += 0.5
        ranked = sorted(range(n), key=lambda i: (sim_w[i], sim_pf[i]), reverse=True)
        for i in ranked[:spots]:
            made[i] += 1
    out = []
    for i, team in enumerate(teams):
        out.append(
            {
                "team_id": team.get("team_id"),
                "name": team.get("name"),
                "playoff_odds": round(100.0 * made[i] / sims, 1),
                "projected_ppg": round(ppg[i], 2),
            }
        )
    out.sort(key=lambda row: row["playoff_odds"], reverse=True)
    return out


def weekly_stdev_note(ppg: float) -> str:
    if ppg <= 0:
        return "No roster projections yet — odds are a prior, not a forecast."
    return f"Simulated remaining games around {ppg:.1f} projected PPG."
