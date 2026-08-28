"""Best-effort ESPN write adapter (lineup, watchlist, waivers). Always preview first."""

from __future__ import annotations

from typing import Any

import requests

from espn_ffl.config import EspnConfig
from espn_ffl.errors import EspnConfigError, EspnConnectionError

WRITE_BASE = "https://lm-api-writes.fantasy.espn.com/apis/v3/games/ffl"


def _cookies(config: EspnConfig) -> dict[str, str]:
    if not config.authenticated:
        raise EspnConfigError("ESPN writes need ESPN_S2 and ESPN_SWID.")
    return {"espn_s2": config.espn_s2 or "", "SWID": config.swid or ""}


def _league_url(config: EspnConfig) -> str:
    return (
        f"{WRITE_BASE}/seasons/{config.year}/segments/0/leagues/{config.league_id}"
    )


def _post(config: EspnConfig, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = _league_url(config) + path
    try:
        response = requests.post(
            url,
            json=payload,
            cookies=_cookies(config),
            timeout=20,
            headers={"Content-Type": "application/json"},
        )
    except requests.RequestException as exc:
        raise EspnConnectionError(f"ESPN write network error: {exc}") from exc
    if response.status_code >= 400:
        raise EspnConnectionError(
            f"ESPN write failed HTTP {response.status_code}: {response.text[:300]}"
        )
    if not response.content:
        return {"ok": True, "status": response.status_code}
    try:
        return response.json()
    except ValueError:
        return {"ok": True, "status": response.status_code, "text": response.text[:300]}


def preview_or_execute(confirm: bool, description: str, payload: dict[str, Any]) -> dict[str, Any]:
    if not confirm:
        return {
            "ok": True,
            "preview": True,
            "description": description,
            "payload": payload,
            "hint": "Re-submit with confirm=true to send this to ESPN.",
        }
    return {"ok": True, "preview": False, "description": description, "payload": payload}


def set_watchlist(config: EspnConfig, player_id: int, watching: bool, confirm: bool) -> dict[str, Any]:
    payload = {"watchList": bool(watching)}
    preview = preview_or_execute(
        confirm,
        f"{'Add' if watching else 'Remove'} ESPN watchlist for player {player_id}",
        payload,
    )
    if preview.get("preview"):
        return preview
    url = f"{WRITE_BASE}/seasons/{config.year}/players/{player_id}"
    try:
        response = requests.post(
            url,
            json=payload,
            cookies=_cookies(config),
            timeout=20,
            headers={"Content-Type": "application/json"},
        )
        if response.status_code >= 400:
            return {
                "ok": False,
                "espn_synced": False,
                "error": f"ESPN watchlist HTTP {response.status_code}",
                "local_saved": True,
            }
        return {"ok": True, "espn_synced": True, "local_saved": True}
    except requests.RequestException as exc:
        return {"ok": False, "espn_synced": False, "error": str(exc), "local_saved": True}


def submit_transaction(
    config: EspnConfig,
    *,
    team_id: int,
    scoring_period: int,
    txn_type: str,
    add_player_id: int | None = None,
    drop_player_id: int | None = None,
    bid: int | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    items = []
    if add_player_id:
        items.append(
            {
                "playerId": int(add_player_id),
                "type": "ADD",
                "fromTeamId": 0,
                "toTeamId": int(team_id),
            }
        )
    if drop_player_id:
        items.append(
            {
                "playerId": int(drop_player_id),
                "type": "DROP",
                "fromTeamId": int(team_id),
                "toTeamId": 0,
            }
        )
    payload: dict[str, Any] = {
        "isPending": txn_type == "WAIVER",
        "executionType": "EXECUTE",
        "type": txn_type,
        "memberId": config.swid,
        "scoringPeriodId": scoring_period,
        "items": items,
    }
    if bid is not None:
        payload["bidAmount"] = int(bid)
    preview = preview_or_execute(
        confirm,
        f"{txn_type} add={add_player_id} drop={drop_player_id} team={team_id}",
        payload,
    )
    if preview.get("preview"):
        return preview
    return {"ok": True, "espn": _post(config, "/transactions/", payload)}


def set_lineup(
    config: EspnConfig,
    *,
    team_id: int,
    scoring_period: int,
    entries: list[dict[str, int]],
    confirm: bool = False,
) -> dict[str, Any]:
    payload = {
        "scoringPeriodId": scoring_period,
        "teams": [
            {
                "id": int(team_id),
                "roster": {"entries": entries},
            }
        ],
    }
    preview = preview_or_execute(confirm, f"Set lineup for team {team_id}", payload)
    if preview.get("preview"):
        return preview
    return {"ok": True, "espn": _post(config, "/roster", payload)}
