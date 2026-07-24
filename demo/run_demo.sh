#!/usr/bin/env bash
# One clean demo run. Records a plain-text transcript to demo/last_run.txt as
# an outage-insurance backup, and prints the colored version to the screen.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"
[ -x .venv/bin/python ] && PY=.venv/bin/python

echo "== Trust-Layer Research Fleet — demo run =="
# Plain-text capture for the backup transcript.
"$PY" run.py --demo --no-color > demo/last_run.txt 2>/dev/null || true
# Colored version to the terminal for the live/recorded demo.
"$PY" run.py --demo
echo
echo "(plain-text transcript saved to demo/last_run.txt)"
