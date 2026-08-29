# Gridiron Intel

HTML command center for ESPN Fantasy Football, built on the `espn_ffl` wrapper around [cwendt94/espn-api](https://github.com/cwendt94/espn-api). Rankings start from [FantasyPros expert consensus](https://www.fantasypros.com/nfl/rankings/half-point-ppr-cheatsheets.php) and are re-ranked with this league's scoring (VBD), waiver rules, opposing-defense strength, and playoff-week tilt.

Local WSL checkout (not mounted in Cloud Agents): `/home/omegasupreme/gridiron-intel`. Set `GRIDIRON_INTEL_HOME` when that tree is on disk.

## Run

```bash
python -m pip install -e '.[dev]'
python -m gridiron_intel
```

Open [http://127.0.0.1:8787](http://127.0.0.1:8787). Private league cookies stay in env (`ESPN_S2`, `ESPN_SWID`, `ESPN_LEAGUE_ID`, `ESPN_YEAR`, `ESPN_TEAM_ID`).

## Chrome draft overlay

Same idea as the FantasyPros Chrome plugin: it launches on the ESPN draft/mock-draft page, reads live `mDraftDetail` with the browser session, and asks this app for pick recs.

1. `chrome://extensions` → Developer mode → Load unpacked → `extension/`
2. Popup: backend URL `http://127.0.0.1:8787`
3. Open the ESPN draft room or mock draft

The overlay is **read-only**. You still click the pick on ESPN.

## What it uses

| Source | Role |
| --- | --- |
| ESPN fantasy v3 (`espn_api`) | League, roster, draft, projections, news |
| FantasyPros ECR HTML (`ecrData`) | Consensus ranks, tiers, expert spread |
| ESPN site injuries/news | Injury board + headlines |
| Local SQLite `data/gridiron.db` | Watches, predraft plan, notes |
| ESPN writes (preview/confirm) | Watchlist, waivers, lineup — unofficial, can break |

## Baselines reviewed (not vendored)

- [cwendt94/espn-api](https://github.com/cwendt94/espn-api) — connection
- [JayMishra-source/Fantasy-Football-AI-CoManager](https://github.com/JayMishra-source/Fantasy-Football-AI-CoManager) — tool names only
- [ngruixin/espn-ff-manager-mcp](https://github.com/ngruixin/espn-ff-manager-mcp) — post-draft manager shape
- [howrealizdat/draft-co-pilot](https://github.com/howrealizdat/draft-co-pilot) — ESPN overlay idea (source is proprietary; not copied)
- [coolstick784/draft-goblin-public](https://github.com/coolstick784/draft-goblin-public) — read-only live draft companion
- Hugging Face [dismalnow/nfl-stats-2021-2025](https://huggingface.co/datasets/dismalnow/nfl-stats-2021-2025) — nflverse historical stats if we add weekly models later

## Player sub-agents

Each dossier fans out concurrently: stats, FantasyPros ranks, injury, news, matchup/SOS, peer compare. A scout brief stitches those into a verdict. No LLM key required.
