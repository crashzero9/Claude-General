from __future__ import annotations

import argparse
import json
import sys

from .client import EspnFantasyClient
from .config import Mode, load_config
from .errors import EspnConfigError, EspnConnectionError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Connect to ESPN Fantasy Football and print a league snapshot JSON."
    )
    parser.add_argument("--league-id", type=int, default=None)
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument("--team-id", type=int, default=None)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument(
        "--private",
        action="store_true",
        help="Require ESPN_S2, ESPN_SWID, and ESPN_LEAGUE_ID (no public default).",
    )
    parser.add_argument(
        "--public",
        action="store_true",
        help="Force public-league mode (ignores cookies for URL selection; still sends them if set).",
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="Print a redacted config (cookie values never included) and exit.",
    )
    args = parser.parse_args(argv)

    if args.private and args.public:
        print("Use only one of --private or --public.", file=sys.stderr)
        return 2

    mode: Mode | None = "private" if args.private else "public" if args.public else None

    try:
        config = load_config(
            league_id=args.league_id,
            year=args.year,
            team_id=args.team_id,
            debug=args.debug,
            mode=mode,
        )
        if args.show_config:
            print(json.dumps(config.redacted(), indent=2))
            return 0
        snapshot = EspnFantasyClient(config).snapshot()
    except (EspnConfigError, EspnConnectionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps(snapshot.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
