# ESPN Fantasy Football on Cursor

How to implement a working ESPN Fantasy Football connection here, using [cwendt94/espn-api](https://github.com/cwendt94/espn-api) (`espn_api` 0.46.0). ESPN has no public fantasy API. This package is the maintained unofficial client for the same v3 JSON the website uses.

Compared with [Fantasy-Football-AI-CoManager](https://github.com/JayMishra-source/Fantasy-Football-AI-CoManager): that repo is a TypeScript **product** (MCP, GitHub Actions, lineup/waiver/trade) that reimplements a thinner ESPN client. It is not a better ESPN SDK. Keep `espn_api` as the connection; steal CoManager tool names later. Full analysis: [espn-api-vs-comanager.md](espn-api-vs-comanager.md).

## What the library actually talks to

| Piece | Value |
| --- | --- |
| Read host | `https://lm-api-reads.fantasy.espn.com/apis/v3/games/` |
| NFL sport code | `ffl` |
| Current-season league URL | `.../ffl/seasons/{year}/segments/0/leagues/{league_id}` |
| Pre-2018 history URL | `.../ffl/leagueHistory/{league_id}?seasonId={year}` |
| News | `https://site.api.espn.com/apis/fantasy/v3/games/ffl/news/players` |
| Python entry | `from espn_api.football import League` |

`League(league_id, year)` immediately fetches views `mTeam`, `mRoster`, `mMatchup`, `mSettings`, `mStandings`, then players, teams, and draft. Extra methods add more views (`mMatchupScore`, `mScoreboard`, `kona_player_info`, `mTransactions2`, …).

**Auth**

- Public league: `league_id` + `year` only.
- Private league: browser cookies `espn_s2` and `SWID` passed into `League(..., espn_s2=..., swid=...)`. Username/password login is dead (reCAPTCHA). Do not revive it.
- Cookie names in this repo are `ESPN_S2` and `ESPN_SWID` only. Never commit or paste values.

Verified from this environment on 2026-08-21 (no cookies):

- League `1234` / `2018` → name `Arizona 1234`, week 17, 10 teams, standings start with `Team 8`.
- League `48153503` / `2019` → `player_info(3139477)` → Patrick Mahomes.
- League `2` / `2018` → `ESPNInvalidLeague`.

## Implement it on Cursor (do not vendor the library)

Keep `espn_api` pinned and wrap it in `espn_ffl/`. That is the whole product surface for agents.

```text
Claude-General/
  espn_ffl/          # config, client, CLI
  tests/             # mocks + live public-league contract
  .cursor/rules/     # same rules for every model
  .env.example       # names only
```

**Desktop Agent**

1. Open this repo. Copy `.env.example` → `.env` (gitignored).
2. For a private league, paste cookies into the env file locally, not into chat.
3. Prompt: *Connect with `EspnFantasyClient` and print `snapshot()`. Do not log cookies.*
4. Run `python -m espn_ffl --show-config` then `python -m espn_ffl --private` then `python -m pytest`.

**Cloud Agent**

1. Public-league tests need egress to `lm-api-reads.fantasy.espn.com` and `site.api.espn.com` (this run is allow-all, so they already work).
2. Private-league tests need dashboard secrets `ESPN_S2`, `ESPN_SWID`, and `ESPN_LEAGUE_ID`. Optional: `ESPN_YEAR` (defaults to the current calendar year), `ESPN_TEAM_ID`. Request those as secrets; do not ask the user to paste cookies into the transcript. `test_private_league_connects_with_env_cookies` skips until all three required names are set.
3. Use the same rules and skills on every model (see `.cursor/rules/30-multi-model-routing.mdc`).

**Later (Ohms / MCP)**

Expose `snapshot`, `scoreboard`, `box_scores`, `free_agents` as MCP tools that call this client. Do not put ESPN HTTP inside the MCP server. Do not fork CoManager’s TypeScript MCP; copy tool names (`get_roster`, `optimize_lineup`, `find_waiver_targets`) onto `espn_ffl` when ready.

## What to test, and which model should write vs run it

| Layer | What | Who writes it | Who runs it |
| --- | --- | --- | --- |
| Unit | Config, cookie pairing, exception mapping, snapshot DTO | Composer 2.5 | any, `pytest` |
| Live public | Historical leagues `1234/2018` and `48153503/2019` | Grok 4.6 | Grok 4.6 Cloud Agent |
| Live private | Real league via secrets; skip if cookies absent | Opus 5 / Sol to design, Grok 4.6 to execute | Cloud Agent with secrets |
| Upstream canary | If ESPN changes JSON, compare `cwendt94/espn-api` `tests/football/integration/` | GPT-5.6 Sol | Grok 4.6 |

Skip live HTTP with `ESPN_SKIP_LIVE=1`. Upstream itself uses those public IDs as a contract (`tests/football/integration/test_league.py`). Live tests retry ESPN TLS drops (`SSLEOFError` on `lm-api-reads.fantasy.espn.com`); that is ESPN-side flake, not a bad league id.

## Best models for *create and test a working API connection*

There is no single best model. Pin the seat to the failure mode.

1. **Grok 4.6 (high, Fast on Pro)** — default for this job. Long-horizon agent: install `espn_api`, hit ESPN, map 401/404, write pytest, commit. This is the model that should *create and test* the first green connection.
2. **Composer 2.5** — once the connection exists, iterate the wrapper, CLI, and unit tests. Lowest latency for a tight edit loop.
3. **GPT-5.6 Sol or Claude Opus 5** — when the ESPN payload is the problem: undocumented nested JSON, view filters (`x-fantasy-filter`), season-year bugs, or a breaking host change. Sol is strong at planning and reading `espn_api` + our wrapper together; Opus 5 is the better “hard correctness” seat if the client must match existing Flauraly/OHMS conventions.
4. **Auto Intelligence** — mixed everyday turns after the client is stable. Keep Grok 4.5/4.6 enabled on the team so the router has a cheap capable model.

**Do not** use a frontier model to change a pytest assertion, and do not use Composer alone for the first private-league 401 debug.

Suggested Cloud Agent prompt:

> Use `espn_ffl.EspnFantasyClient` against public league 1234/2018. Do not print cookies. Add a failing test only if ESPN’s contract moved. Prefer Grok 4.6; switch to Opus 5/Sol if `EspnFantasyRequests.checkRequestStatus` or view params need a change.

## Auth and secrets (env-var names only)

From a logged-in browser on `fantasy.espn.com`: DevTools → Application → Cookies → `espn_s2` and `SWID`. Keep braces on `SWID` if present. URL-encoded `espn_s2` is decoded automatically.

| Name | Public | Private | Used for |
| --- | --- | --- | --- |
| `ESPN_LEAGUE_ID` | defaults to `1234` | required (no default) | league URL |
| `ESPN_YEAR` | defaults to `2018` | defaults to current calendar year | season segment |
| `ESPN_S2` | unused | required | cookie `espn_s2` |
| `ESPN_SWID` | unused | required | cookie `SWID` |
| `ESPN_TEAM_ID` | optional | optional | selects `my_team` in the snapshot |
| `ESPN_DEBUG` | no | no | print ESPN request/response via upstream logger (can include cookies — leave off) |
| `ESPN_SKIP_LIVE` | no | no | skip live pytest |

`python -m espn_ffl --private` refuses to run without cookies and a real league id. `python -m espn_ffl --show-config` prints `set`/`missing` only.

`EspnConfig` rejects setting only one cookie. Upstream `EspnFantasyRequests` raises `ESPNAccessDenied` when cookies are missing or wrong, and retries the alternate league/history URL on HTTP 401.

## Commands

```bash
python -m pip install -e '.[dev]'
python -m espn_ffl --league-id 1234 --year 2018
python -m espn_ffl --show-config
python -m espn_ffl --private
python -m pytest
python -m pytest -m "not private"
ESPN_SKIP_LIVE=1 python -m pytest
```
