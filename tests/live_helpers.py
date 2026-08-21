from __future__ import annotations

import os
import time
from typing import Callable, TypeVar

import pytest

from espn_ffl.errors import EspnConnectionError

T = TypeVar("T")


def skip_if_live_disabled() -> None:
    if os.environ.get("ESPN_SKIP_LIVE", "").strip() in {"1", "true", "TRUE"}:
        pytest.skip("ESPN_SKIP_LIVE is set")


def private_env_ready() -> bool:
    return bool(
        os.environ.get("ESPN_S2", "").strip()
        and os.environ.get("ESPN_SWID", "").strip()
        and os.environ.get("ESPN_LEAGUE_ID", "").strip()
    )


def skip_unless_private_env() -> None:
    skip_if_live_disabled()
    if not private_env_ready():
        pytest.skip(
            "Private-league live test needs ESPN_S2, ESPN_SWID, and ESPN_LEAGUE_ID"
        )


def retry_espn(op: Callable[[], T], *, attempts: int = 3) -> T:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            return op()
        except EspnConnectionError as exc:
            last_error = exc
            if "network error" not in str(exc).lower() or attempt == attempts - 1:
                raise
            time.sleep(0.5 * (attempt + 1))
    raise last_error  # pragma: no cover
