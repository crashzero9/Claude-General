#!/usr/bin/env bash
set -euo pipefail

# Idempotent Cloud Agent bootstrap for espn_ffl (cwendt94/espn-api wrapper).
python3 -m pip install --user -e '.[dev]'
