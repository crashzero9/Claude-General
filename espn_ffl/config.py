from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal
from urllib.parse import unquote

from .errors import EspnConfigError

Mode = Literal["public", "private"]

PUBLIC_DEFAULT_LEAGUE_ID = 1234
PUBLIC_DEFAULT_YEAR = 2018


def current_season_year() -> int:
    """Calendar year. Override with ESPN_YEAR for a specific season."""
    return date.today().year


def _optional_int(name: str, default: int | None = None) -> int | None:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise EspnConfigError(f"{name} must be an integer, got {raw!r}") from exc


def _optional_str(name: str) -> str | None:
    raw = os.environ.get(name, "").strip()
    return raw or None


def _decode_espn_s2(raw: str | None) -> str | None:
    if not raw:
        return None
    if "%" in raw:
        return unquote(raw)
    return raw


@dataclass(frozen=True)
class EspnConfig:
    league_id: int
    year: int
    espn_s2: str | None = None
    swid: str | None = None
    team_id: int | None = None
    debug: bool = False
    mode: Mode = "public"

    @property
    def authenticated(self) -> bool:
        return bool(self.espn_s2 and self.swid)

    def require_complete_cookies(self) -> None:
        if bool(self.espn_s2) != bool(self.swid):
            raise EspnConfigError(
                "Private-league auth needs both ESPN_S2 and ESPN_SWID; "
                "set both or neither."
            )

    def require_private(self) -> None:
        self.require_complete_cookies()
        if not self.authenticated:
            raise EspnConfigError(
                "Private-league mode needs ESPN_S2 and ESPN_SWID "
                "(browser cookies from fantasy.espn.com)."
            )

    def redacted(self) -> dict[str, Any]:
        """Safe to print. Cookie values are never included."""
        return {
            "mode": self.mode,
            "league_id": self.league_id,
            "year": self.year,
            "team_id": self.team_id,
            "authenticated": self.authenticated,
            "espn_s2": "set" if self.espn_s2 else "missing",
            "swid": "set" if self.swid else "missing",
            "debug": self.debug,
        }


def load_config(
    *,
    league_id: int | None = None,
    year: int | None = None,
    espn_s2: str | None = None,
    swid: str | None = None,
    team_id: int | None = None,
    debug: bool = False,
    mode: Mode | None = None,
) -> EspnConfig:
    """Load connection settings. Cookie values never have defaults."""
    resolved_s2 = _decode_espn_s2(
        espn_s2 if espn_s2 is not None else _optional_str("ESPN_S2")
    )
    resolved_swid = swid if swid is not None else _optional_str("ESPN_SWID")
    has_cookies = bool(resolved_s2 and resolved_swid)
    resolved_mode: Mode = mode or ("private" if has_cookies else "public")

    if resolved_mode == "private":
        resolved_league = (
            league_id if league_id is not None else _optional_int("ESPN_LEAGUE_ID")
        )
        if resolved_league is None:
            raise EspnConfigError(
                "Private-league mode needs ESPN_LEAGUE_ID "
                "(no public-league default)."
            )
        resolved_year = (
            year if year is not None else _optional_int("ESPN_YEAR", current_season_year())
        )
    else:
        resolved_league = (
            league_id
            if league_id is not None
            else _optional_int("ESPN_LEAGUE_ID", PUBLIC_DEFAULT_LEAGUE_ID)
        )
        resolved_year = (
            year if year is not None else _optional_int("ESPN_YEAR", PUBLIC_DEFAULT_YEAR)
        )

    config = EspnConfig(
        league_id=int(resolved_league),
        year=int(resolved_year or 0),
        espn_s2=resolved_s2,
        swid=resolved_swid,
        team_id=team_id if team_id is not None else _optional_int("ESPN_TEAM_ID"),
        debug=debug or os.environ.get("ESPN_DEBUG", "").strip() in {"1", "true", "TRUE"},
        mode=resolved_mode,
    )
    if config.league_id <= 0:
        raise EspnConfigError("ESPN_LEAGUE_ID must be a positive integer")
    if config.year < 2018:
        raise EspnConfigError("ESPN_YEAR must be 2018 or later (v3 league endpoint)")
    config.require_complete_cookies()
    if config.mode == "private":
        config.require_private()
    return config
