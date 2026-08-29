# Claude-General

General repo for Claude Code / Cursor non-project items.

## Gridiron Intel

ESPN-connected HTML command center: draft through waivers, FantasyPros consensus as the ranking baseline, player sub-agents for stats/news/injuries, and a Chrome overlay for live/mock drafts.

```bash
python -m pip install -e '.[dev]'
python -m gridiron_intel          # http://127.0.0.1:8787
python -m pytest
```

Docs: [docs/gridiron-intel.md](docs/gridiron-intel.md). ESPN client: [docs/espn-fantasy-on-cursor.md](docs/espn-fantasy-on-cursor.md).

## ESPN Fantasy Football client

Thin wrapper around [cwendt94/espn-api](https://github.com/cwendt94/espn-api).

```bash
python -m espn_ffl --league-id 1234 --year 2018
python -m espn_ffl --private
python -m espn_ffl --show-config
```
