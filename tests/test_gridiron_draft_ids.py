def test_empty_espn_pick_is_not_drafted():
    from gridiron_intel.service import GridironService

    class FakeReq:
        def get_league_draft(self):
            return {"draftDetail": {"picks": [{"playerId": -1}, {"playerId": 0}, {"playerId": 4429795}]}}

    svc = object.__new__(GridironService)
    svc.client = type("C", (), {"league": type("L", (), {"espn_request": FakeReq()})()})()
    assert svc._drafted_ids() == {4429795}
