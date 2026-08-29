from __future__ import annotations

import pytest

from gridiron_intel.service import GridironService

from live_helpers import retry_espn, skip_unless_private_env

pytestmark = [pytest.mark.live, pytest.mark.private]


def test_private_league_overview_half_ppr():
    skip_unless_private_env()
    overview = retry_espn(lambda: GridironService().league_overview())
    assert overview["name"]
    assert overview["scoring"]["label"] in {"Half-PPR", "PPR", "Standard"}
    assert overview["draft"]["type"] in {"SNAKE", "AUCTION", "OFFLINE", "SNAIL"}
    assert overview["authenticated"] is True
    assert overview["teams"]
    mine = [t for t in overview["teams"] if t["is_mine"]]
    if mine:
        assert mine[0]["team_id"]
