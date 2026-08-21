from __future__ import annotations

import os
from dataclasses import dataclass

from .errors import EspnConfigError

DEFAULT_PUBLIC_LEAGUE_ID = 1234
DEFAULT_PUBLIC_YEAR = 2018


def _optional_int(name: str, default: int) -> int:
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


@dataclass(frozen=True)
class EspnConfig:
    league_id: int
    year: int
    espn_s2: str | None = None
    swid: str | None = None
    debug: bool = False

    @property
    def authenticated(self) -> bool:
        return bool(self.espn_s2 and self.swid)

    def require_complete_cookies(self) -> None:
        if bool(self.espn_s2) != bool(self.swid):
            raise EspnConfigError(
                "Private-league auth needs both ESPN_S2 and ESPN_SWID; "
                "set both or neither."
            )


def load_config(
    *,
    league_id: int | None = None,
    year: int | None = None,
    espn_s2: str | None = None,
    swid: str | None = None,
    debug: bool = False,
) -> EspnConfig:
    """Load connection settings. Cookie values never have defaults."""
    config = EspnConfig(
        league_id=league_id if league_id is not None else _optional_int("ESPN_LEAGUE_ID", DEFAULT_PUBLIC_LEAGUE_ID),
        year=year if year is not None else _optional_int("ESPN_YEAR", DEFAULT_PUBLIC_YEAR),
        espn_s2=espn_s2 if espn_s2 is not None else _optional_str("ESPN_S2"),
        swid=swid if swid is not None else _optional_str("ESPN_SWID"),
        debug=debug or os.environ.get("ESPN_DEBUG", "").strip() in {"1", "true", "TRUE"},
    )
    if config.league_id <= 0:
        raise EspnConfigError("ESPN_LEAGUE_ID must be a positive integer")
    if config.year < 2018:
        raise EspnConfigError("ESPN_YEAR must be 2018 or later (v3 league endpoint)")
    config.require_complete_cookies()
    return config
