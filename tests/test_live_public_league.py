from __future__ import annotations

import os
import time
from typing import Callable, TypeVar

import pytest

from espn_ffl.client import EspnFantasyClient
from espn_ffl.config import EspnConfig
from espn_ffl.errors import EspnConnectionError

pytestmark = pytest.mark.live

T = TypeVar("T")


def _skip_live() -> None:
    if os.environ.get("ESPN_SKIP_LIVE", "").strip() in {"1", "true", "TRUE"}:
        pytest.skip("ESPN_SKIP_LIVE is set")


def _retry_espn(op: Callable[[], T], *, attempts: int = 3) -> T:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            return op()
        except EspnConnectionError as exc:
            last_error = exc
            if "network error" not in str(exc).lower() or attempt == attempts - 1:
                raise
            time.sleep(0.5 * (attempt + 1))
    raise last_error  # pragma: no cover


def test_public_2018_league_connects():
    _skip_live()
    snapshot = _retry_espn(
        lambda: EspnFantasyClient(EspnConfig(league_id=1234, year=2018)).snapshot()
    )
    assert snapshot.name == "Arizona 1234"
    assert snapshot.current_week == 17
    assert snapshot.nfl_week == 18
    assert snapshot.team_count == 10
    assert snapshot.authenticated is False
    assert snapshot.standings[0].name == "Team 8"
    assert len(snapshot.standings) == 10


def test_public_2019_player_lookup():
    _skip_live()
    league = _retry_espn(
        lambda: EspnFantasyClient(EspnConfig(league_id=48153503, year=2019)).connect()
    )
    player = league.player_info(playerId=3139477)
    assert player.name == "Patrick Mahomes"


def test_unknown_league_is_mapped():
    _skip_live()
    with pytest.raises(EspnConnectionError, match="does not exist"):
        _retry_espn(
            lambda: EspnFantasyClient(EspnConfig(league_id=2, year=2018)).connect()
        )
