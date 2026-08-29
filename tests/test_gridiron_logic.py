from gridiron_intel.names import fold, player_key
from gridiron_intel.rankings import blend_rank, scoring_to_fp_key
from gridiron_intel.recommend import (
    attach_vbd,
    reception_points,
    replacement_ranks,
    roster_need,
    scoring_label,
    snake_overalls,
)
from gridiron_intel.store import GridironStore


def test_name_fold_strips_suffixes():
    assert fold("Jahmyr Gibbs Jr.") == fold("Jahmyr Gibbs")
    assert player_key("Bijan Robinson", "ATL", "RB") == player_key("Bijan Robinson", "ATL", "RB")


def test_half_ppr_detection():
    fmt = [{"abbr": "REC", "label": "Each reception", "points": 0.5}]
    rec = reception_points(fmt)
    assert rec == 0.5
    assert scoring_label(rec) == "Half-PPR"
    assert scoring_to_fp_key(rec) == "HALF"


def test_ppr_and_standard():
    assert scoring_to_fp_key(1.0) == "PPR"
    assert scoring_to_fp_key(0.0) == "STD"


def test_snake_overalls_seventh_pick_ten_team():
    overalls = snake_overalls(6, 10, 4)
    assert overalls[:4] == [7, 14, 27, 34]


def test_vbd_and_need():
    players = [
        {"name": "A", "position": "RB", "projected": 300},
        {"name": "B", "position": "RB", "projected": 200},
        {"name": "C", "position": "RB", "projected": 100},
        {"name": "D", "position": "WR", "projected": 250},
    ]
    attach_vbd(players, team_count=2, slots={"RB": 1, "WR": 1, "QB": 1, "TE": 1, "RB/WR/TE": 0})
    rb = [p for p in players if p["position"] == "RB"]
    assert rb[0]["vbd"] > rb[-1]["vbd"]
    need = roster_need([{"position": "RB"}], {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "K": 1, "D/ST": 1, "RB/WR/TE": 1})
    assert need["remaining"]["RB"] == 1
    assert need["remaining"]["WR"] == 2


def test_replacement_ranks_scale_with_league_size():
    ranks = replacement_ranks(10, {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "RB/WR/TE": 1})
    assert ranks["QB"] >= 10
    assert ranks["RB"] >= 20


def test_blend_rank_weights_fantasypros():
    blended = blend_rank(10, 20, 30)
    assert blended == 17.0  # 0.5*10 + 0.3*20 + 0.2*30


def test_store_watch_roundtrip(tmp_path):
    store = GridironStore(tmp_path / "t.db")
    store.add_watch(1, "Test Player", "RB", "DET", "sleeper")
    rows = store.list_watches()
    assert rows[0]["name"] == "Test Player"
    strat = store.get_strategy()
    assert "round_plan" in strat
    store.save_strategy({"philosophy": "BPA"})
    assert store.get_strategy()["philosophy"] == "BPA"
    store.remove_watch(1)
    assert store.list_watches() == []
