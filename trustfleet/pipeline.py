"""Pipeline — question -> research -> claims -> adversarial verify -> labels."""

from __future__ import annotations

import time
from typing import Any, Callable

from .claims import extract_claims
from .llm import LLM
from .researcher import research
from .verifiers import verify_claims


def run(
    question: str,
    *,
    demo: bool = False,
    n_verifiers: int = 3,
    on_step: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Run the full trust-layer pipeline and return a structured result."""
    log = on_step or (lambda _msg: None)
    llm = LLM()
    started = time.monotonic()

    log(f"Researcher answering via {llm.label()} ...")
    r = research(question, llm, demo=demo)

    log("Extracting atomic claims ...")
    claims = extract_claims(r["answer"], llm)

    log(f"Adversarial pool verifying {len(claims)} claims "
        f"({n_verifiers} verifiers each) ...")
    verdicts = verify_claims(claims, r.get("sources", []), llm, n_verifiers)

    counts = {"green": 0, "yellow": 0, "red": 0}
    for v in verdicts:
        counts[v["label"]] += 1
    checks = {
        "sent": sum(len(v["votes"]) for v in verdicts),
        "no_answer": sum(v["tally"]["no_answer"] for v in verdicts),
    }

    return {
        "question": r["question"],
        "answer": r["answer"],
        "sources": r.get("sources", []),
        "mode": r.get("mode", "unknown"),
        "backend": llm.label(),
        "n_verifiers": n_verifiers,
        "claims": verdicts,
        "counts": counts,
        "checks": checks,
        "elapsed_s": round(time.monotonic() - started, 1),
    }
