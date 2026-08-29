"""Local SQLite for watches, predraft strategy, notes, and ESPN-sync attempts."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(os.environ.get("GRIDIRON_DB", "data/gridiron.db"))

DEFAULT_STRATEGY = {
    "name": "Pick-7 half-PPR snake",
    "philosophy": "Best player available with a WR/RB lean. Wait on QB, K, and D/ST.",
    "round_plan": [
        {"round": 1, "target": "Elite RB or WR (BPA)", "avoid": "QB / TE reach / K / DST"},
        {"round": 2, "target": "The other of RB/WR; do not panic-reach TE", "avoid": "QB"},
        {"round": 3, "target": "RB/WR depth or elite TE if value (Bowers/McBride range)", "avoid": "K / DST"},
        {"round": 4, "target": "Best remaining starter; TE if still empty and value", "avoid": "K / DST"},
        {"round": 5, "target": "High-upside WR/RB; QB only if elite falls", "avoid": "K / DST"},
        {"round": 6, "target": "Fill flex; QB if the cliff is here", "avoid": "K / DST"},
        {"round": 7, "target": "QB if empty, else upside bench", "avoid": "K / DST"},
        {"round": 8, "target": "Bench scorer / handcuff if featured", "avoid": "K / DST"},
        {"round": 13, "target": "DST with easy weeks 15-17", "avoid": ""},
        {"round": 14, "target": "Kicker with dome / good offense", "avoid": ""},
    ],
    "sleepers": [],
    "do_not_draft": [],
    "stack_targets": [],
    "qb_round_floor": 6,
    "k_dst_round_floor": 13,
}


class GridironStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or DEFAULT_DB)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS watches (
                    player_id INTEGER PRIMARY KEY,
                    name TEXT,
                    position TEXT,
                    team TEXT,
                    note TEXT,
                    created_at REAL,
                    espn_synced INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS notes (
                    player_id INTEGER PRIMARY KEY,
                    body TEXT,
                    updated_at REAL
                );
                CREATE TABLE IF NOT EXISTS strategy (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload TEXT,
                    updated_at REAL
                );
                CREATE TABLE IF NOT EXISTS mock_picks (
                    overall INTEGER PRIMARY KEY,
                    player_id INTEGER,
                    team_id INTEGER,
                    created_at REAL
                );
                """
            )
            row = conn.execute("SELECT payload FROM strategy WHERE id = 1").fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO strategy (id, payload, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(DEFAULT_STRATEGY), time.time()),
                )

    def list_watches(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM watches ORDER BY created_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def add_watch(
        self,
        player_id: int,
        name: str,
        position: str = "",
        team: str = "",
        note: str = "",
        espn_synced: bool = False,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO watches (player_id, name, position, team, note, created_at, espn_synced)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(player_id) DO UPDATE SET
                    name=excluded.name,
                    position=excluded.position,
                    team=excluded.team,
                    note=excluded.note,
                    espn_synced=excluded.espn_synced
                """,
                (player_id, name, position, team, note, time.time(), int(espn_synced)),
            )
        return next(w for w in self.list_watches() if w["player_id"] == player_id)

    def remove_watch(self, player_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM watches WHERE player_id = ?", (player_id,))

    def get_strategy(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM strategy WHERE id = 1").fetchone()
        payload = json.loads(row["payload"]) if row else dict(DEFAULT_STRATEGY)
        return payload

    def save_strategy(self, payload: dict[str, Any]) -> dict[str, Any]:
        merged = dict(DEFAULT_STRATEGY)
        merged.update(payload or {})
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO strategy (id, payload, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, updated_at=excluded.updated_at",
                (json.dumps(merged), time.time()),
            )
        return merged

    def get_note(self, player_id: int) -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT body FROM notes WHERE player_id = ?", (player_id,)
            ).fetchone()
        return row["body"] if row else ""

    def save_note(self, player_id: int, body: str) -> str:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO notes (player_id, body, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(player_id) DO UPDATE SET body=excluded.body, updated_at=excluded.updated_at",
                (player_id, body, time.time()),
            )
        return body
