from fastapi.testclient import TestClient

from gridiron_intel.app import app


def test_health_is_redacted(monkeypatch):
    monkeypatch.setenv("ESPN_S2", "super-secret-s2")
    monkeypatch.setenv("ESPN_SWID", "{super-secret-swid}")
    monkeypatch.setenv("ESPN_LEAGUE_ID", "584004")
    monkeypatch.setenv("ESPN_YEAR", "2026")
    import gridiron_intel.app as appmod

    appmod._service = None
    client = TestClient(app)
    data = client.get("/api/health").json()
    assert data["ok"] is True
    assert data["config"]["espn_s2"] == "set"
    assert "super-secret" not in str(data)


def test_index_serves_html():
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert b"Gridiron Intel" in res.content
