#!/usr/bin/env python3
"""Trust-Layer Research Fleet — one-command entrypoint.

  python run.py --demo                         # recorded research, trap fact -> RED (paid LLM calls, no You.com key)
  python run.py --question "your question"     # live: You.com research + adversarial verify
  python run.py --demo --json                  # machine-readable output

Environment (see .env.example):
  ANTHROPIC_API_KEY   default verifier/researcher backend
  YOUCOM_API_KEY      enables live You.com research (else --demo fixture is used)
"""

from __future__ import annotations

import argparse
import json
import sys

from trustfleet import pipeline
from trustfleet.render import render


def main() -> int:
    ap = argparse.ArgumentParser(description="Trust-Layer Research Fleet")
    ap.add_argument("--question", "-q", help="research question to answer and verify")
    ap.add_argument("--demo", action="store_true",
                    help="use the recorded research; the model calls are live and paid (trap fact flips to RED)")
    ap.add_argument("--verifiers", "-n", type=int, default=3,
                    help="adversarial verifiers per claim (default 3)")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a report")
    ap.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    args = ap.parse_args()

    if not args.demo and not args.question:
        ap.error("provide --question \"...\" or --demo")

    question = args.question or "demo"
    steps: list[str] = []

    def on_step(msg: str) -> None:
        steps.append(msg)
        if not args.json:
            print(f"  · {msg}", file=sys.stderr, flush=True)

    try:
        result = pipeline.run(
            question, demo=args.demo, n_verifiers=args.verifiers, on_step=on_step
        )
    except Exception as exc:  # surface config/errors cleanly, no traceback wall
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render(result, no_color=args.no_color))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
