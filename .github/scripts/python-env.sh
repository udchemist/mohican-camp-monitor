#!/usr/bin/env bash
# Make a fresh Python environment for this run (on the PC doing the checks)
# and tell later steps where its python is, via $PY. Works on Windows
# (Git Bash), macOS and Linux.
set -euo pipefail
TMP="$RUNNER_TEMP"
if command -v cygpath >/dev/null 2>&1; then TMP="$(cygpath -u "$RUNNER_TEMP")"; fi
VENV="$TMP/venv"
if command -v py >/dev/null 2>&1; then BASE="py -3"
elif command -v python3 >/dev/null 2>&1; then BASE="python3"
else BASE="python"; fi
$BASE -m venv "$VENV"
if [ -x "$VENV/Scripts/python" ] || [ -f "$VENV/Scripts/python.exe" ]; then PYBIN="$VENV/Scripts/python"; else PYBIN="$VENV/bin/python"; fi
"$PYBIN" -m pip install --quiet --disable-pip-version-check -r requirements.txt
echo "PY=$PYBIN" >> "$GITHUB_ENV"
"$PYBIN" --version
