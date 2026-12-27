#!/usr/bin/env bash
# One clean demo run, paid for once. Prints the colored report to the screen and
# saves a plain-text copy to demo/last_run.txt as an outage-insurance backup.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"
[ -x .venv/bin/python ] && PY=.venv/bin/python

echo "== Trust-Layer Research Fleet — demo run =="
"$PY" run.py --demo --save demo/last_run.txt
echo
echo "(plain-text transcript saved to demo/last_run.txt)"
