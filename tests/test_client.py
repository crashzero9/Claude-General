from __future__ import annotations

from types import SimpleNamespace

import pytest
import requests

from espn_api.requests.espn_requests import ESPNAccessDenied, ESPNInvalidLeague
from espn_ffl.cli import main
from espn_ffl.client import EspnFantasyClient
from espn_ffl.config import EspnConfig, current_season_year, load_config
from espn_ffl.errors import EspnConfigError, EspnConnectionError


def test_load_config_defaults_to_public_historical_league(monkeypatch):
    monkeypatch.delenv("ESPN_LEAGUE_ID", raising=False)
    monkeypatch.delenv("ESPN_YEAR", raising=False)
    monkeypatch.delenv("ESPN_S2", raising=False)
    monkeypatch.delenv("ESPN_SWID", raising=False)
    monkeypatch.delenv("ESPN_TEAM_ID", raising=False)
    config = load_config()
    assert config.league_id == 1234
    assert config.year == 2018
    assert config.mode == "public"
    assert config.authenticated is False
    assert config.redacted()["espn_s2"] == "missing"
    assert config.redacted()["swid"] == "missing"


def test_load_config_rejects_half_cookies(monkeypatch):
    monkeypatch.setenv("ESPN_S2", "cookie-value")
    monkeypatch.delenv("ESPN_SWID", raising=False)
    with pytest.raises(EspnConfigError, match="both ESPN_S2 and ESPN_SWID"):
        load_config()


def test_load_config_rejects_pre_v3_year(monkeypatch):
    monkeypatch.setenv("ESPN_YEAR", "2017")
    with pytest.raises(EspnConfigError, match="2018 or later"):
        load_config()


def test_private_mode_requires_league_id_and_cookies(monkeypatch):
    monkeypatch.delenv("ESPN_LEAGUE_ID", raising=False)
    monkeypatch.delenv("ESPN_S2", raising=False)
    monkeypatch.delenv("ESPN_SWID", raising=False)
    with pytest.raises(EspnConfigError, match="ESPN_LEAGUE_ID"):
        load_config(mode="private")

    monkeypatch.setenv("ESPN_LEAGUE_ID", "99999")
    with pytest.raises(EspnConfigError, match="ESPN_S2 and ESPN_SWID"):
        load_config(mode="private")


def test_cookies_select_private_mode_and_current_year(monkeypatch):
    monkeypatch.setenv("ESPN_S2", "AEB%2Fabc")
    monkeypatch.setenv("ESPN_SWID", "{AAAA-BBBB}")
    monkeypatch.setenv("ESPN_LEAGUE_ID", "555")
    monkeypatch.setenv("ESPN_TEAM_ID", "3")
    monkeypatch.delenv("ESPN_YEAR", raising=False)
    config = load_config()
    assert config.mode == "private"
    assert config.league_id == 555
    assert config.year == current_season_year()
    assert config.team_id == 3
    assert config.espn_s2 == "AEB/abc"
    assert config.swid == "{AAAA-BBBB}"
    redacted = config.redacted()
    assert redacted["authenticated"] is True
    assert redacted["espn_s2"] == "set"
    assert redacted["swid"] == "set"
    assert "AEB" not in str(redacted)
    assert "AAAA" not in str(redacted)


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
    assert snapshot.mode == "public"
    assert snapshot.authenticated is False
    assert snapshot.my_team is None
    assert snapshot.standings[0].name == "Team 8"
    assert snapshot.to_dict()["standings"][0]["wins"] == 11


def test_private_snapshot_passes_cookies_and_selects_my_team():
    team = SimpleNamespace(
        team_id=3,
        team_name="My Squad",
        wins=4,
        losses=1,
        ties=0,
        points_for=500.0,
        points_against=400.0,
        standing=2,
        final_standing=2,
    )
    fake_league = SimpleNamespace(
        league_id=555,
        year=2026,
        current_week=1,
        nfl_week=1,
        teams=[team],
        settings=SimpleNamespace(name="Private League"),
        standings=lambda: [team],
    )
    captured = {}

    def factory(**kwargs):
        captured.update(kwargs)
        return fake_league

    config = EspnConfig(
        league_id=555,
        year=2026,
        espn_s2="s2-secret",
        swid="{SWID}",
        team_id=3,
        mode="private",
    )
    snapshot = EspnFantasyClient(config, league_factory=factory).snapshot()
    assert captured["espn_s2"] == "s2-secret"
    assert captured["swid"] == "{SWID}"
    assert snapshot.mode == "private"
    assert snapshot.authenticated is True
    assert snapshot.my_team is not None
    assert snapshot.my_team.team_id == 3
    assert "s2-secret" not in str(snapshot.to_dict())
    assert "{SWID}" not in str(config.redacted())


def test_connect_require_auth_without_cookies():
    client = EspnFantasyClient(EspnConfig(league_id=1, year=2026, mode="private"))
    with pytest.raises(EspnConfigError, match="ESPN_S2 and ESPN_SWID"):
        client.connect()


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


def test_cli_show_config_is_redacted(monkeypatch, capsys):
    monkeypatch.setenv("ESPN_S2", "super-secret-s2")
    monkeypatch.setenv("ESPN_SWID", "{super-secret-swid}")
    monkeypatch.setenv("ESPN_LEAGUE_ID", "555")
    monkeypatch.setenv("ESPN_YEAR", "2026")
    assert main(["--show-config"]) == 0
    out = capsys.readouterr().out
    assert '"mode": "private"' in out
    assert '"espn_s2": "set"' in out
    assert "super-secret" not in out


def test_cli_private_without_env_fails(monkeypatch, capsys):
    monkeypatch.delenv("ESPN_S2", raising=False)
    monkeypatch.delenv("ESPN_SWID", raising=False)
    monkeypatch.delenv("ESPN_LEAGUE_ID", raising=False)
    assert main(["--private"]) == 1
    captured = capsys.readouterr()
    assert "ESPN_LEAGUE_ID" in captured.err
    assert captured.out == ""
