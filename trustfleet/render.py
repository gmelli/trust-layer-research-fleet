"""Terminal rendering — green / yellow / red per claim, readable at a glance."""

from __future__ import annotations

import os
import sys
from typing import Any

_ANSI = {
    "green": "\033[42m\033[30m",
    "yellow": "\033[43m\033[30m",
    "red": "\033[41m\033[97m",
    "reset": "\033[0m",
    "dim": "\033[2m",
    "bold": "\033[1m",
}
_DOT = {"green": "🟢", "yellow": "🟡", "red": "🔴"}
_WORD = {"green": "GREEN", "yellow": "YELLOW", "red": " RED "}


def _color_enabled(no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def render(result: dict[str, Any], no_color: bool = False) -> str:
    use = _color_enabled(no_color)

    def c(key: str, text: str) -> str:
        return f"{_ANSI[key]}{text}{_ANSI['reset']}" if use else text

    lines: list[str] = []
    lines.append("")
    lines.append(c("bold", "  TRUST-LAYER RESEARCH FLEET"))
    lines.append(c("dim", f"  backend={result['backend']}  mode={result['mode']}  "
                          f"verifiers={result['n_verifiers']}  {result['elapsed_s']}s"))
    lines.append("")
    lines.append(c("bold", "  Question:"))
    lines.append(f"    {result['question']}")
    lines.append("")
    lines.append(c("bold", "  Answer:"))
    for chunk in _wrap(result["answer"], 92):
        lines.append(f"    {chunk}")
    lines.append("")
    lines.append(c("bold", "  Per-claim verdicts:"))
    lines.append("")

    for i, v in enumerate(result["claims"], 1):
        label = v["label"]
        badge = (
            f"{_DOT[label]} {c(label, ' ' + _WORD[label] + ' ')}"
            if use
            else f"{_DOT[label]} [{_WORD[label].strip()}]"
        )
        tally = v["tally"]
        dead = f" / no answer {tally['no_answer']}" if tally["no_answer"] else ""
        tally_s = c("dim", f"(refute {tally['refuted']} / support {tally['supported']} "
                           f"/ unsure {tally['uncertain']}{dead})")
        lines.append(f"  {i}. {badge}  {tally_s}")
        for chunk in _wrap(v["claim"], 88):
            lines.append(f"       {chunk}")
        if v["evidence"]:
            tag = "refuted by" if label != "green" else "confirmed by"
            for j, chunk in enumerate(_wrap(f"{tag}: {v['evidence']}", 88)):
                prefix = "       " if j else "       ↳ "
                lines.append(c("dim", f"{prefix}{chunk}") if not j else c("dim", f"         {chunk}"))
        lines.append("")

    counts = result["counts"]
    sent, dead = result["checks"]["sent"], result["checks"]["no_answer"]
    summary = (f"  {counts['green']} green   {counts['yellow']} yellow   "
               f"{counts['red']} red")
    total = f"  {sent} checks, {dead} gave no answer"
    undecided = sum(1 for v in result["claims"] if not v["tally"]["refuted"] and not v["tally"]["supported"])
    if not result["claims"]:
        total += ": no claim was found, so nothing was checked."
    elif not sent:
        total += ": no verifier ran, so nothing was checked."
    elif dead == sent:
        total += " (--json shows why): no claim was verified."
    elif dead:
        total += " (--json shows why): not every claim was fully checked."
    elif undecided:  # every check answered, but none could say yes or no
        total += f": no verifier could decide {undecided} of the claims."
    else:
        summary += "   —   no extracted claim shipped unverified."
        total += "."
    lines.append(c("bold", summary))
    lines.append(c("bold", total))
    lines.append("")
    return "\n".join(lines)


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    out: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        out.append(cur)
    return out or [""]
