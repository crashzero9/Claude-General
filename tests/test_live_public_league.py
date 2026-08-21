from __future__ import annotations

import pytest

from espn_ffl.client import EspnFantasyClient
from espn_ffl.config import EspnConfig
from espn_ffl.errors import EspnConnectionError

from live_helpers import retry_espn, skip_if_live_disabled

pytestmark = pytest.mark.live


def test_public_2018_league_connects():
    skip_if_live_disabled()
    snapshot = retry_espn(
        lambda: EspnFantasyClient(EspnConfig(league_id=1234, year=2018)).snapshot()
    )
    assert snapshot.name == "Arizona 1234"
    assert snapshot.current_week == 17
    assert snapshot.nfl_week == 18
    assert snapshot.team_count == 10
    assert snapshot.authenticated is False
    assert snapshot.mode == "public"
    assert snapshot.standings[0].name == "Team 8"
    assert len(snapshot.standings) == 10


def test_public_2019_player_lookup():
    skip_if_live_disabled()
    league = retry_espn(
        lambda: EspnFantasyClient(EspnConfig(league_id=48153503, year=2019)).connect()
    )
    player = league.player_info(playerId=3139477)
    assert player.name == "Patrick Mahomes"


def test_unknown_league_is_mapped():
    skip_if_live_disabled()
    with pytest.raises(EspnConnectionError, match="does not exist"):
        retry_espn(
            lambda: EspnFantasyClient(EspnConfig(league_id=2, year=2018)).connect()
        )
