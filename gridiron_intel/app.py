"""FastAPI app serving the Gridiron Intel HTML command center."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from espn_ffl.errors import EspnConfigError, EspnConnectionError

from .service import GridironService

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

app = FastAPI(title="Gridiron Intel", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_service: GridironService | None = None


def service() -> GridironService:
    global _service
    if _service is None:
        _service = GridironService()
    return _service


class WatchIn(BaseModel):
    player_id: int
    note: str = ""
    confirm_espn: bool = False


class StrategyIn(BaseModel):
    payload: dict[str, Any]


class NoteIn(BaseModel):
    player_id: int
    body: str = ""


class LineupIn(BaseModel):
    entries: list[dict[str, int]]
    confirm: bool = False


class TxnIn(BaseModel):
    type: str = "WAIVER"
    add_player_id: int | None = None
    drop_player_id: int | None = None
    bid: int | None = None
    confirm: bool = False
    scoring_period: int | None = None


class DraftSyncIn(BaseModel):
    drafted_ids: list[int] = Field(default_factory=list)


@app.get("/api/health")
def health() -> dict[str, Any]:
    svc = service()
    return {
        "ok": True,
        "app": "gridiron-intel",
        "config": svc.config.redacted(),
        "local_agent": svc.local_agent_home,
    }


@app.get("/api/league")
def league() -> dict[str, Any]:
    try:
        return service().league_overview()
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/board")
def board(
    position: str | None = Query(default=None),
    available: bool = True,
) -> dict[str, Any]:
    try:
        return service().board(position=position, available_only=available)
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/draft")
def draft() -> dict[str, Any]:
    try:
        return service().draft_state()
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/draft/sync")
def draft_sync(body: DraftSyncIn) -> dict[str, Any]:
    return service().ingest_draft_snapshot(body.drafted_ids)


@app.get("/api/recommendations")
def recommendations(limit: int = 8) -> dict[str, Any]:
    try:
        return service().recommendations(limit=limit)
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/roster")
def roster() -> dict[str, Any]:
    try:
        return service().my_roster()
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/player/{player_id}")
def player(player_id: int) -> dict[str, Any]:
    try:
        return service().player_dossier(player_id)
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/compare")
def compare(ids: str = Query(..., description="Comma-separated ESPN player ids")) -> dict[str, Any]:
    player_ids = [int(part) for part in ids.split(",") if part.strip().isdigit()]
    if len(player_ids) < 2:
        raise HTTPException(status_code=400, detail="Need at least two player ids")
    try:
        return service().compare(player_ids)
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/news")
def news() -> dict[str, Any]:
    return service().news_hub()


@app.get("/api/reports")
def reports() -> dict[str, Any]:
    try:
        return service().reports()
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/waivers")
def waivers(position: str | None = None) -> dict[str, Any]:
    try:
        return service().waiver_board(position)
    except (EspnConfigError, EspnConnectionError) as ext:
        raise HTTPException(status_code=502, detail=str(ext)) from ext


@app.get("/api/watches")
def watches() -> dict[str, Any]:
    return {"watches": service().store.list_watches()}


@app.post("/api/watches")
def toggle_watch(body: WatchIn) -> dict[str, Any]:
    return service().toggle_watch(body.player_id, body.note, body.confirm_espn)


@app.get("/api/strategy")
def get_strategy() -> dict[str, Any]:
    return service().store.get_strategy()


@app.post("/api/strategy")
def post_strategy(body: StrategyIn) -> dict[str, Any]:
    return service().save_strategy(body.payload)


@app.post("/api/notes")
def post_note(body: NoteIn) -> dict[str, Any]:
    return {"player_id": body.player_id, "body": service().store.save_note(body.player_id, body.body)}


@app.post("/api/espn/lineup")
def espn_lineup(body: LineupIn) -> dict[str, Any]:
    try:
        return service().apply_lineup(body.entries, confirm=body.confirm)
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/espn/transaction")
def espn_txn(body: TxnIn) -> dict[str, Any]:
    try:
        return service().apply_transaction(body.model_dump())
    except (EspnConfigError, EspnConnectionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/refresh")
def refresh() -> dict[str, Any]:
    service().invalidate()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")
