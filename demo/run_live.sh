#!/usr/bin/env bash
# Live Deep Research run — sources the gitignored .env (never echoes the key),
# runs one live You.com Research API query end-to-end, and captures the terminal
# output as demo/live_run.txt (the real-endpoint demo artifact + proof of use).
# Self-locating (LC-3) so it runs prompt-free by path from any cwd.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
Q="${1:-Give me a briefing on the James Webb Space Telescope.}"
.venv/bin/python run.py -q "$Q" 2>&1 | tee demo/live_run.txt
