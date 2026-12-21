#!/usr/bin/env bash
# Make a fresh Python environment for this run (on the self-hosted PC) and
# tell later steps where its python is, via $PY.
set -euo pipefail
VENV="$(cygpath -u "$RUNNER_TEMP")/venv"
if command -v py >/dev/null 2>&1; then BASE="py -3"; else BASE="python"; fi
$BASE -m venv "$VENV"
"$VENV/Scripts/python" -m pip install --quiet --disable-pip-version-check -r requirements.txt
echo "PY=$VENV/Scripts/python" >> "$GITHUB_ENV"
"$VENV/Scripts/python" --version
