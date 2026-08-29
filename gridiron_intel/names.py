"""Normalize player names so FantasyPros, ESPN, and Sleeper rows can join."""

from __future__ import annotations

import re
import unicodedata

_SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b", re.I)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def fold(text: str | None) -> str:
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", str(text))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = _SUFFIX.sub("", ascii_text.lower())
    return _NON_ALNUM.sub("", ascii_text)


def player_key(name: str | None, team: str | None = None, position: str | None = None) -> str:
    team_part = fold(team)[:3]
    pos_part = fold(position)[:3]
    return f"{fold(name)}|{team_part}|{pos_part}"


def display_name(name: str | None) -> str:
    return (name or "").strip()
