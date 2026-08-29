from __future__ import annotations

import pytest

from espn_ffl.client import EspnFantasyClient
from espn_ffl.config import EspnConfig, load_config
from espn_ffl.errors import EspnConnectionError

from live_helpers import retry_espn, skip_if_live_disabled, skip_unless_private_env

pytestmark = [pytest.mark.live, pytest.mark.private]

# Same private-league id upstream uses to force a cookie 401.
_PRIVATE_PROBE_LEAGUE_ID = 368876
_FAKE_S2 = "AEF1234567890ABCDE1234567890ABCD"
_FAKE_SWID = "{D0C25A4C-2A0D-4E56-8E7F-20A10B663272}"


def test_wrong_cookies_are_denied():
    skip_if_live_disabled()
    client = EspnFantasyClient(
        EspnConfig(
            league_id=_PRIVATE_PROBE_LEAGUE_ID,
            year=2018,
            espn_s2=_FAKE_S2,
            swid=_FAKE_SWID,
            mode="private",
        )
    )
    with pytest.raises(EspnConnectionError, match="denied league access"):
        retry_espn(client.connect)


def test_private_league_connects_with_env_cookies():
    skip_unless_private_env()
    config = load_config(mode="private")
    snapshot = retry_espn(lambda: EspnFantasyClient(config).snapshot())
    assert snapshot.authenticated is True
    assert snapshot.mode == "private"
    assert snapshot.league_id == config.league_id
    assert snapshot.year == config.year
    assert snapshot.team_count >= 2
    assert snapshot.name
    if config.team_id is not None:
        assert snapshot.my_team is not None
        assert snapshot.my_team.team_id == config.team_id
    dumped = str(snapshot.to_dict())
    assert config.espn_s2 not in dumped
    assert config.swid not in dumped
