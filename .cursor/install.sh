#!/usr/bin/env bash
# Idempotent Cloud Agent install for the Flauraly / Violet workspace.
#
# Sets up a shared Python virtualenv used to run and test the two OHMS
# FastMCP servers that live in sibling repositories:
#   - Ohms       (hardened, current)  -> github.com/crashzero9/Ohms
#   - ohms-mcp   (Phase-1 scaffold)   -> github.com/crashzero9/ohms-mcp
#
# The two Obsidian vault repos (claude-optimization-vault, flauraly-violet-vault)
# are content-only and need no build step, so they are checked out for token
# scope but not processed here.
#
# Safe to run repeatedly and safe when a sibling repo is not checked out.
set -euo pipefail

REPOS="/agent/repos"
VENV="${OHMS_VENV:-$HOME/.venvs/ohms}"

echo "==> Ensuring python3 venv support is available"
if ! python3 -c 'import ensurepip' >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq python3-venv
fi

echo "==> Creating virtualenv at $VENV (if missing)"
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV"
fi
PY="$VENV/bin/python"

"$PY" -m pip install --upgrade pip -q

# Core runtime + test dependencies shared by both servers.
# NOTE: mcp is pinned to the 1.x line on purpose. mcp 2.0.0 is a breaking
# release that removed `mcp.server.fastmcp`, which both servers import.
echo "==> Installing base runtime + test dependencies (mcp pinned to <2)"
"$PY" -m pip install -q \
  "mcp[cli]<2" \
  "uvicorn>=0.30" \
  "starlette>=0.37" \
  "python-dotenv>=1.0" \
  "httpx>=0.27" \
  "pydantic>=2.7" \
  "pytest>=8.0" \
  "pytest-asyncio>=0.23"

# Editable / requirements installs, guarded so a missing repo never fails setup.
if [ -f "$REPOS/Ohms/pyproject.toml" ]; then
  echo "==> Installing Ohms (editable, with test extras)"
  "$PY" -m pip install -q -e "$REPOS/Ohms[test]"
fi

if [ -f "$REPOS/ohms-mcp/requirements.txt" ]; then
  echo "==> Installing ohms-mcp requirements"
  "$PY" -m pip install -q -r "$REPOS/ohms-mcp/requirements.txt"
fi

# Editable/requirements installs above can pull mcp 2.x back in transitively
# (it satisfies their `>=1.0` constraint). Re-assert the 1.x pin last.
echo "==> Re-asserting mcp 1.x pin"
"$PY" -m pip install -q "mcp[cli]<2"

echo "==> Done. $("$PY" -m pip show mcp | grep -i '^Version') (mcp)"
echo "    venv: $VENV"
