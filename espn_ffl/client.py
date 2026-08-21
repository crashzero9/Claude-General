from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable

import requests
from espn_api.football import League
from espn_api.requests.espn_requests import (
    ESPNAccessDenied,
    ESPNInvalidLeague,
    ESPNUnknownError,
)

from .config import EspnConfig, load_config
from .errors import EspnConfigError, EspnConnectionError

LeagueFactory = Callable[..., Any]


@dataclass(frozen=True)
class TeamSnapshot:
    team_id: int
    name: str
    wins: int
    losses: int
    ties: int
    points_for: float
    points_against: float
    standing: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LeagueSnapshot:
    league_id: int
    year: int
    name: str
    current_week: int
    nfl_week: int
    team_count: int
    authenticated: bool
    mode: str
    standings: list[TeamSnapshot]
    my_team: TeamSnapshot | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["standings"] = [team.to_dict() for team in self.standings]
        payload["my_team"] = self.my_team.to_dict() if self.my_team else None
        return payload


def _team_snapshot(team: Any) -> TeamSnapshot:
    return TeamSnapshot(
        team_id=int(team.team_id),
        name=str(team.team_name),
        wins=int(team.wins),
        losses=int(team.losses),
        ties=int(team.ties),
        points_for=round(float(team.points_for), 2),
        points_against=round(float(team.points_against), 2),
        standing=int(team.final_standing or team.standing or 0),
    )


class EspnFantasyClient:
    """Cursor-facing wrapper around ``espn_api.football.League``.

    Pass ``league_factory`` in tests. Cookie values stay on the League
    constructor and are never logged.
    """

    def __init__(
        self,
        config: EspnConfig | None = None,
        *,
        league_factory: LeagueFactory = League,
    ) -> None:
        self.config = config or load_config()
        self._league_factory = league_factory
        self._league: Any | None = None

    def connect(self, *, fetch_league: bool = True, require_auth: bool | None = None) -> Any:
        needs_auth = self.config.mode == "private" if require_auth is None else require_auth
        if needs_auth and not self.config.authenticated:
            raise EspnConfigError(
                "Private-league connection needs ESPN_S2 and ESPN_SWID."
            )
        try:
            self._league = self._league_factory(
                league_id=self.config.league_id,
                year=self.config.year,
                espn_s2=self.config.espn_s2,
                swid=self.config.swid,
                fetch_league=fetch_league,
                debug=self.config.debug,
            )
        except ESPNAccessDenied as exc:
            raise EspnConnectionError(
                "ESPN denied league access. Public leagues need a valid "
                "ESPN_LEAGUE_ID/ESPN_YEAR; private leagues also need ESPN_S2 and ESPN_SWID."
            ) from exc
        except ESPNInvalidLeague as exc:
            raise EspnConnectionError(
                f"ESPN league {self.config.league_id} does not exist for {self.config.year}."
            ) from exc
        except ESPNUnknownError as exc:
            raise EspnConnectionError(f"ESPN request failed: {exc}") from exc
        except requests.RequestException as exc:
            raise EspnConnectionError(f"ESPN network error: {exc}") from exc
        return self._league

    @property
    def league(self) -> Any:
        if self._league is None:
            return self.connect()
        return self._league

    def snapshot(self) -> LeagueSnapshot:
        league = self.league
        settings_name = getattr(getattr(league, "settings", None), "name", "") or ""
        teams = [_team_snapshot(team) for team in getattr(league, "standings", lambda: [])()]
        my_team = None
        if self.config.team_id is not None:
            my_team = next((team for team in teams if team.team_id == self.config.team_id), None)
        return LeagueSnapshot(
            league_id=int(league.league_id),
            year=int(league.year),
            name=settings_name,
            current_week=int(getattr(league, "current_week", 0) or 0),
            nfl_week=int(getattr(league, "nfl_week", 0) or 0),
            team_count=len(getattr(league, "teams", []) or []),
            authenticated=self.config.authenticated,
            mode=self.config.mode,
            standings=teams,
            my_team=my_team,
        )
