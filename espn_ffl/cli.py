from __future__ import annotations

import argparse
import json
import sys

from .client import EspnFantasyClient
from .config import load_config
from .errors import EspnConfigError, EspnConnectionError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Connect to ESPN Fantasy Football and print a league snapshot JSON."
    )
    parser.add_argument("--league-id", type=int, default=None)
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args(argv)

    try:
        config = load_config(league_id=args.league_id, year=args.year, debug=args.debug)
        snapshot = EspnFantasyClient(config).snapshot()
    except (EspnConfigError, EspnConnectionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps(snapshot.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
