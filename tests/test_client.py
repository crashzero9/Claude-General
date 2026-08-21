from __future__ import annotations

from types import SimpleNamespace

import pytest

import requests

from espn_ffl.client import EspnFantasyClient, LeagueSnapshot
from espn_ffl.config import EspnConfig, load_config
from espn_ffl.errors import EspnConfigError, EspnConnectionError
from espn_api.requests.espn_requests import ESPNAccessDenied, ESPNInvalidLeague


def test_load_config_defaults_to_public_historical_league(monkeypatch):
    monkeypatch.delenv("ESPN_LEAGUE_ID", raising=False)
    monkeypatch.delenv("ESPN_YEAR", raising=False)
    monkeypatch.delenv("ESPN_S2", raising=False)
    monkeypatch.delenv("ESPN_SWID", raising=False)
    config = load_config()
    assert config.league_id == 1234
    assert config.year == 2018
    assert config.authenticated is False


def test_load_config_rejects_half_cookies(monkeypatch):
    monkeypatch.setenv("ESPN_S2", "cookie-value")
    monkeypatch.delenv("ESPN_SWID", raising=False)
    with pytest.raises(EspnConfigError, match="both ESPN_S2 and ESPN_SWID"):
        load_config()


def test_load_config_rejects_pre_v3_year(monkeypatch):
    monkeypatch.setenv("ESPN_YEAR", "2017")
    with pytest.raises(EspnConfigError, match="2018 or later"):
        load_config()


def test_snapshot_from_fake_league():
    team = SimpleNamespace(
        team_id=1,
        team_name="Team 8",
        wins=11,
        losses=2,
        ties=0,
        points_for=1601.0,
        points_against=1200.0,
        standing=1,
        final_standing=1,
    )
    fake_league = SimpleNamespace(
        league_id=1234,
        year=2018,
        current_week=17,
        nfl_week=18,
        teams=[team],
        settings=SimpleNamespace(name="Arizona 1234"),
        standings=lambda: [team],
    )

    def factory(**kwargs):
        assert kwargs["league_id"] == 1234
        assert kwargs["espn_s2"] is None
        return fake_league

    client = EspnFantasyClient(EspnConfig(league_id=1234, year=2018), league_factory=factory)
    snapshot = client.snapshot()
    assert snapshot == LeagueSnapshot(
        league_id=1234,
        year=2018,
        name="Arizona 1234",
        current_week=17,
        nfl_week=18,
        team_count=1,
        authenticated=False,
        standings=snapshot.standings,
    )
    assert snapshot.standings[0].name == "Team 8"
    assert snapshot.to_dict()["standings"][0]["wins"] == 11


def test_connect_maps_access_denied():
    def factory(**kwargs):
        raise ESPNAccessDenied("espn_s2 and swid are required")

    client = EspnFantasyClient(EspnConfig(league_id=1, year=2024), league_factory=factory)
    with pytest.raises(EspnConnectionError, match="denied league access"):
        client.connect()


def test_connect_maps_network_error():
    def factory(**kwargs):
        raise requests.exceptions.SSLError("EOF occurred in violation of protocol")

    client = EspnFantasyClient(EspnConfig(league_id=1234, year=2018), league_factory=factory)
    with pytest.raises(EspnConnectionError, match="network error"):
        client.connect()


def test_connect_maps_invalid_league():
    def factory(**kwargs):
        raise ESPNInvalidLeague("League 2 does not exist")

    client = EspnFantasyClient(EspnConfig(league_id=2, year=2018), league_factory=factory)
    with pytest.raises(EspnConnectionError, match="does not exist"):
        client.connect()
