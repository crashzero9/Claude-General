# Claude-General

General repo for Claude Code / Cursor non-project items.

## ESPN Fantasy Football

Thin wrapper around [cwendt94/espn-api](https://github.com/cwendt94/espn-api). How to run it on Cursor, which models to use, and the verified public-league contract: [docs/espn-fantasy-on-cursor.md](docs/espn-fantasy-on-cursor.md). Comparison with [Fantasy-Football-AI-CoManager](https://github.com/JayMishra-source/Fantasy-Football-AI-CoManager): [docs/espn-api-vs-comanager.md](docs/espn-api-vs-comanager.md).

```bash
python -m pip install -e '.[dev]'
python -m espn_ffl --league-id 1234 --year 2018
python -m espn_ffl --private
python -m pytest
```
