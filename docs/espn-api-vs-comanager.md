# espn-api vs Fantasy-Football-AI-CoManager

Comparison of [cwendt94/espn-api](https://github.com/cwendt94/espn-api) (and the `espn_ffl` wrapper in this repo) with [JayMishra-source/Fantasy-Football-AI-CoManager](https://github.com/JayMishra-source/Fantasy-Football-AI-CoManager). They are not two implementations of the same layer. One is a data SDK. The other is a product that reimplements a thinner ESPN client and then adds AI/MCP/automation on top.

**Recommendation for Cursor / this repo:** keep `espn_api` as the ESPN connection. Do not fork CoManager as the API layer. Steal CoManager’s *product* ideas (MCP tool names, lineup/waiver/trade, scheduled jobs) and implement them later on `espn_ffl`, preferably as Ohms FastMCP tools rather than a second TypeScript MCP stack.

## Layer mismatch

| | cwendt94/espn-api + `espn_ffl` | Fantasy-Football-AI-CoManager |
| --- | --- | --- |
| What it is | Unofficial ESPN Fantasy **library** plus a thin Cursor wrapper | Personal **application**: GitHub Actions + Claude Desktop MCP + Express/React POC |
| Language | Python 3.11+ (`espn_api` 0.46.0) | TypeScript / Node |
| Stars / maturity | ~940 stars, ~50 contributors, PyPI, CI, public-league integration tests | 2 stars, single-author, docs and code disagree |
| ESPN HTTP | One client: `EspnFantasyRequests` | Three copies: `server/`, `mcp-server/`, `shared/` |
| Uses espn-api? | Yes | No. Hand-rolled axios against the same v3 host |
| Sports | NFL, NBA, NHL, MLB, WNBA | NFL only |
| Years | Constructor arg; pre-2018 history URL; 2018+ v3 | Hardcoded **2025** in the live MCP client (`private year = 2025`, season start `2025-09-04`). Server routes still mix 2024 and 2025. CLAUDE.md still says 2024. Today is 2026. |
| Public league without cookies | Yes (verified here: `1234/2018`) | Possible, but the MCP path warns if cookies are missing |
| Auth | Cookies `espn_s2` + `SWID`. Username/password **removed** (reCAPTCHA) | Same cookies, plus **Puppeteer DisneyID login** that espn-api already abandoned |
| Objects | `League`, `Team`, `Player`, `BoxScore`, `Matchup`, `Activity`, `Transaction`, `Settings`, draft picks | Ad-hoc `LeagueInfo` / `TeamRoster` / `Player` DTOs; weekly vs season projection heuristics |
| Extra data | ESPN only | FantasyPros, weather, news, DuckDuckGo/cheerio search |
| AI | None | Gemini / Claude / OpenAI / Perplexity, cost monitor, A/B, “learning engine” |
| MCP | Not yet (planned on `espn_ffl`) | Claude Desktop **stdio**. Live `index.ts` registers only `my_roster` and `web_search`. `index-new.ts` and README advertise 10–40 tools that are not wired in the default server. |
| Automation | None | GitHub Actions + Discord; Thursday/Sunday/Monday/Tuesday CLI commands |
| Tests | Upstream football integration tests + this repo’s 10 pytest cases (6 unit, 3 live, 1 network-map) | No `*.test.ts` / `*.spec.ts`. Scripts and a cookie-gated `ESPNIntegrationTester` |
| Fit with Ohms | Python, env-var secrets, FastMCP later | Parallel TypeScript MCP, not FastMCP, not the Ohms pin (`mcp[cli]<2`) |

They share one fact: both hit

`https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{year}/segments/0/leagues/{id}`

with views such as `mRoster`, `mTeam`, `mMatchup`, `kona_player_info`. CoManager did not discover a different ESPN API. It reimplemented a subset of espn-api’s request layer, then built product around it.

## ESPN client quality

**espn-api** already solved the hard ESPN parts:

- 401 → retry alternate `leagueHistory` vs `seasons/.../leagues` URL
- Typed exceptions: `ESPNAccessDenied`, `ESPNInvalidLeague`, `ESPNUnknownError`
- `x-fantasy-filter` for free agents, box scores, transactions, player cards
- `debug=True` request/response logger
- `year` is data, not a constant
- Historical public leagues as a CI contract (`1234/2018`, `48153503/2019`)

**CoManager’s axios client** is a thinner read:

- League info, roster, players, matchups, transactions
- Cookie header or public access
- HTML-vs-JSON check (login page instead of JSON)
- Custom week math from a hardcoded 2025-09-04 start
- Heuristic: if a “weekly” projection is >25–35 points, treat it as a season total
- `console.log` of league ids and cookie presence in the Express server
- Duplicate files (`mcp-server/src/services/espnApi.ts` vs `shared/src/services/espnApi.ts`) that can drift

CoManager’s auth extras are a liability, not an advantage. `espnAuth.ts` drives headless Chrome through DisneyID iframes/modals. espn-api’s own comment is that username/password no longer works without reCAPTCHA. CoManager’s README already says cookies expire in ~30 days and Puppeteer is the fallback when ESPN’s login page changes. For Cursor Cloud Agents that means Chromium, credentials in the environment, and a scraper that will break. Cookie env vars (`ESPN_S2`, `ESPN_SWID`) are the only durable path, and espn-api already uses them.

## Product surface (where CoManager is ahead)

If the goal is “AI co-manager,” CoManager has the right *shape*:

| Capability | CoManager | espn-api / `espn_ffl` |
| --- | --- | --- |
| Lineup optimize / start-sit | Tools exist (`optimize_lineup`, projection sort by slot) | Not built; `box_scores` + roster are the inputs |
| Waiver / trade | Tools exist (not registered on live MCP `index.ts`) | `free_agents`, `transactions`, `recent_activity` are the inputs |
| Multi-league | GitHub secrets `LEAGUE_1_ID` / team id | One league per `EspnConfig` today |
| Claude Desktop | stdio MCP | Not in this repo |
| Scheduled analysis | Actions + Discord | None |
| FantasyPros / news / weather | Yes | No; add later as separate clients |

Caveat: the **running** MCP server is not the advertised one. `fantasy-engine/mcp-server/src/index.ts` only exposes `my_roster` and `web_search`. The richer tool list lives in `index-new.ts` and in unregistered files under `src/tools/`. README still says “10+ MCP tools.” Treat CoManager as a backlog of tool names, not as a working assistant you can drop into Cursor.

Docs also drift: MCP README paths still say `fantasy-poc/mcp-server`; CLAUDE.md says season 2024 while code defaults to 2025; `draftApi.ts` still has `year = 2024`.

## How this maps onto Cursor

CoManager is built for **Claude Desktop + GitHub Actions + Gemini**. This workspace is **Cursor + Claude-General + Ohms FastMCP**.

| Cursor concern | espn-api path | CoManager path |
| --- | --- | --- |
| First green ESPN call | `EspnFantasyClient.snapshot()` + pytest against public 2018 league | Needs Node, cookies, year 2025 hardcoded; no public-league pytest |
| Cloud Agent | Python, pip, live HTTP | `npm` workspaces, Chromium for Puppeteer, many env keys |
| Secrets | `ESPN_S2`, `ESPN_SWID`, `ESPN_LEAGUE_ID`, `ESPN_YEAR` | Same cookies plus `LEAGUE_*_TEAM_ID`, `GEMINI_API_KEY`, Discord webhook |
| Model routing | Thin Python wrapper; Grok 4.6 to connect, Composer to edit, Sol/Opus for ESPN JSON | Large TS monorepo; Opus/Sol to untangle duplicates, Grok to run it |
| Ohms | Same language as existing FastMCP servers | Second MCP stack (stdio, `@modelcontextprotocol/sdk`) next to Ohms |

Forking CoManager into this repo would import: hardcoded 2025, three ESPN clients, Puppeteer, cheerio search, and an MCP entrypoint that does not match its README. That is more work than wrapping espn-api and adding tools incrementally.

## What to take from CoManager (later)

After `espn_ffl` stays the connection:

1. MCP tool names, not their HTTP: `get_roster`, `optimize_lineup`, `find_waiver_targets`, `analyze_trade` — implemented in Python on `EspnFantasyClient`.
2. Cookie + league + team env layout (`ESPN_S2`, `ESPN_SWID`, `ESPN_LEAGUE_ID`, add `ESPN_TEAM_ID` when lineup tools exist).
3. Scheduled Cloud Agent / Actions cadence (Thursday lineup, Monday waivers) once the client is private-league proven.
4. Optional FantasyPros as a **second** client. Do not scrape it from inside the ESPN wrapper.

Do not take: Puppeteer Disney login, hardcoded season/week, duplicate axios services, DuckDuckGo/cheerio as “web_search,” mixing LLM providers into the ESPN client.

## Models for this comparison vs next build

| Job | Model |
| --- | --- |
| This architecture comparison | GPT-5.6 Sol or Claude Opus 5 (done here on Grok 4.6) |
| Keep testing `espn_ffl` live | Grok 4.6 |
| Port one CoManager tool (`get_roster`) onto `espn_ffl` | Composer 2.5 after the snapshot DTO is stable |
| Untangle CoManager if you ever vendor a tool algorithm | Opus 5 / Sol — duplicates and 2024/2025 drift |

## Bottom line

Use **espn-api** to talk to ESPN. Use **CoManager** as a product spec, not as the API framework. The connection we already verified (`1234/2018`, Mahomes on `48153503/2019`) is the espn-api path. CoManager would not have given a year-parameterized, cookie-optional, tested client without first rewriting its own ESPN layer for 2026.
