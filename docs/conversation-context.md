# Conversation context — Gridiron Intel ESPN command center

**Date:** 2026-08-28 through 2026-08-29 (UTC)  
**Repo:** `crashzero9/Claude-General`  
**Branch:** `cursor/gridiron-intel-frontend-1910`  
**Cloud Agent run:** https://cursor.com/agents/bc-0446f795-42c4-4972-9805-dbdaa63a1910  
**Environment:** https://cursor.com/dashboard/cloud-agents/environments/e/60c9f5e1-9d55-11f1-a7d1-d6b4613131ce  

This file packages the working context of the agent conversation that built the Gridiron Intel HTML command center. Cookie values are never recorded here. Use env-var **names** only: `ESPN_S2`, `ESPN_SWID`, `ESPN_LEAGUE_ID`, `ESPN_YEAR`, `ESPN_TEAM_ID`.

---

## User requests (in order)

1. **Build a user-facing HTML app** to manage the NFL fantasy team from draft through the season, using:
   - the NFL team agent a.k.a. **gridiron-intel**
   - the existing **ESPN fantasy API** connection
   - live stats per player via **sub-agents**
   - drill-down for reports, stats, comparisons, news, scout notes, injuries
   - adjustments in the UI that can carry over to ESPN (watches, predraft strategy)
   - recommendations based on league config (PPR, waiver order, opponent strength, standings, playoff odds)
   - **FantasyPros as the ranking baseline**
   - live/real-time data, especially during the actual draft
   - a Chrome-plugin-style draft assistant (like FantasyPros) for upcoming mock drafts
   - search GitHub / Hugging Face / other repos for baselines
   - questions and recommendations at the start of the reply
2. **Follow-up pointers** for where the original agent and Cloud environment live:
   - Environment: `https://cursor.com/dashboard/cloud-agents/environments/e/60c9f5e1-9d55-11f1-a7d1-d6b4613131ce`
   - Local WSL path: `\\wsl.localhost\Ubuntu\home\omegasupreme\gridiron-intel`
3. **This turn:** package the conversation context in a markdown file and give its location.

---

## What was not available in the Cloud Agent

| Source | Result |
| --- | --- |
| WSL ` /home/omegasupreme/gridiron-intel` | Not mounted on this VM |
| GitHub `crashzero9/gridiron-intel` (and similar names) | Repo does not exist / not accessible |
| Environment repos | Only `github.com/crashzero9/claude-general` |
| `main` at conversation start | README only (`# Claude-General`) |

The Cloud Agent therefore implemented Gridiron Intel **inside Claude-General**, with `GRIDIRON_INTEL_HOME` as a hook for the WSL tree when it is on disk.

**Follow-up needed:** push the WSL `gridiron-intel` repo to GitHub and add it to the Cloud environment so later agents can merge the original player-agent code.

---

## ESPN connection already in this environment

Secrets were already injected (names only; values never logged). Redacted config:

- mode: `private`
- `ESPN_LEAGUE_ID`: set (584004)
- `ESPN_YEAR`: 2026
- `ESPN_TEAM_ID`: 2
- `ESPN_S2` / `ESPN_SWID`: set

Prior work on other branches (not merged to `main` at the time):

- `cursor/espn-fantasy-api-review-fca8` — `espn_ffl` wrapper around `cwendt94/espn-api` 0.46.0
- `cursor/espn-pr2-install-e207` — install-only PR

Those files were brought onto this branch as the ESPN client.

---

## Live league facts (probed 2026-08-28)

Do not treat this as a substitute for a live ESPN fetch; settings can change.

| Field | Value |
| --- | --- |
| League name | League of Extraordinary Asses |
| Season | 2026 |
| Teams | 10 |
| Scoring | Head-to-head points, **Half-PPR** (`REC` = 0.5) |
| Roster | 1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX (`RB/WR/TE`), 1 D/ST, 1 K, 7 BE, 2 IR |
| Draft | SNAKE, 16 rounds, 90s/pick, **not started** at probe time |
| Draft date | 2026-08-30 22:30 UTC (available 21:30 UTC) |
| Pick order | `[3, 6, 7, 10, 1, 8, 2, 4, 5, 11]` → team 2 is **slot 7** (overalls 7, 14, 27, 34, …) |
| User team | team_id **2** |
| Waivers | `WAIVERS_TRADITIONAL` (budget 100 exists but `isUsingAcquisitionBudget` is false), 24h, process hour 11 |
| Playoffs | 4 teams, 15-week regular season |
| ESPN empty pick id | `playerId: -1` (must treat `<= 0` as undrafted) |

---

## What was built

Package: `gridiron_intel/` FastAPI app + static HTML UI + Chrome MV3 overlay.

Run:

```bash
python -m pip install -e '.[dev]'
python -m gridiron_intel          # http://127.0.0.1:8787
python -m pytest
```

Chrome overlay: `chrome://extensions` → Developer mode → Load unpacked → `extension/`. Backend URL default `http://127.0.0.1:8787`. Overlay is **read-only**; picks are still made on ESPN.

### UI surfaces

Command, Draft room, Predraft plan, Roster, Waivers, Player intel, Compare, Reports, News/injuries, Settings.

Player drill-down runs six concurrent sub-agents: stats, rankings, injury, news, matchup, compare, plus a scout brief.

### Ranking / recs model

- Baseline: FantasyPros ECR HTML `ecrData` (Half-PPR cheatsheet; ~109 experts when tested)
- Blend: 50% FP ECR, 30% ESPN projection rank, 20% ESPN ownership rank
- VBD under **this league's** scoring
- Need bonus from remaining starters; delay QB / K / D/ST per predraft plan
- Simple Monte Carlo playoff prior (pre-draft all ~40% with 4 of 10 spots)
- Local SQLite `data/gridiron.db` (gitignored): watches, strategy, notes
- ESPN writes (watchlist / waiver / lineup): **preview unless `confirm=true`**

### Important implementation detail

ESPN pre-draft pick slots use `playerId: -1`, not `0`. Filtering with truthiness treated every slot as drafted. Fixed in `gridiron_intel/service.py` and `extension/content.js`.

---

## Baselines reviewed (not vendored)

| Source | Use |
| --- | --- |
| [cwendt94/espn-api](https://github.com/cwendt94/espn-api) | ESPN connection (`espn_api==0.46.0`) |
| [JayMishra-source/Fantasy-Football-AI-CoManager](https://github.com/JayMishra-source/Fantasy-Football-AI-CoManager) | Product/tool names only — do not fork ESPN HTTP |
| [ngruixin/espn-ff-manager-mcp](https://github.com/ngruixin/espn-ff-manager-mcp) | Post-draft manager shape |
| [howrealizdat/draft-co-pilot](https://github.com/howrealizdat/draft-co-pilot) | Overlay *idea* only (source proprietary; not copied) |
| [coolstick784/draft-goblin-public](https://github.com/coolstick784/draft-goblin-public) | Read-only live draft companion pattern |
| Hugging Face [dismalnow/nfl-stats-2021-2025](https://huggingface.co/datasets/dismalnow/nfl-stats-2021-2025) | nflverse historical stats, not wired in yet |
| FantasyPros public ECR page | Live consensus ranks (no official API key in env) |

---

## Open questions / recommendations from the session

1. Push WSL `gridiron-intel` to GitHub and add it to the Cloud environment.
2. Confirm mock-draft venue: **ESPN mock room + Chrome overlay** (FantasyPros-plugin path), not this app clicking picks for you.
3. A FantasyPros API key would be more stable than scraping `ecrData`.
4. ESPN writes are unofficial; keep the confirm gate.
5. Confirm draft time in the user's local timezone (stored as 2026-08-30 22:30 UTC).

---

## Repo map

```
espn_ffl/                 ESPN client (cwendt94/espn-api wrapper)
gridiron_intel/           FastAPI service, rankings, intel agents, writes, store
web/                      HTML / CSS / JS command center
extension/                Chrome MV3 draft overlay
docs/espn-fantasy-on-cursor.md
docs/espn-api-vs-comanager.md
docs/gridiron-intel.md
docs/conversation-context.md   ← this file
tests/                    unit + live ESPN tests
.env.example              env-var names only
```

---

## Verification already done

- Unit tests: config/redaction, Half-PPR detection, snake overalls for slot 7, VBD/need, store, health endpoint, empty pick ids.
- Live ESPN: public 2018 contract + private 2026 overview.
- Live API against the private league: health (redacted), league Half-PPR slot 7, recs led by Jahmyr Gibbs (ECR 1, VBD ~162), 30 headlines / injury board, player dossier 6/6 agents ok, waiver **preview** (not executed), draft on-clock overall 1 with 6 picks until team 2.
- Browser: command center, draft room, predraft plan, news/injuries, Gibbs intel drawer.

Server in the Cloud Agent was bound at `http://127.0.0.1:8787` during that session; start it again after a new boot.

---

## Secrets rule (do not violate)

Never paste `espn_s2` / `SWID` into chat, markdown, tests, or git. `EspnConfig.redacted()` prints `set` / `missing` only. Copy cookies from a logged-in `fantasy.espn.com` browser into dashboard secrets or local `.env`.
