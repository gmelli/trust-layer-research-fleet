"""Adversarial verifier pool — the trust layer.

Each claim faces a pool of N independent verifiers, each prompted to REFUTE it
and each given a lens in turn: numbers, dates/attribution, source agreement,
over-claims, and from the fifth on over again. A refutation with no evidence text counts
as "uncertain"; nothing checks what the evidence says. A verifier that gives no
answer (an API error, or a reply without a verdict) is counted as such. The
pool's verdicts are aggregated into a single green/yellow/red label per claim.

This is the acceptance GATE: a claim has to survive a firing squad of skeptics
to be shown green. It is refutation-as-gate, not post-hoc RAG.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .llm import LLM

# Distinct adversarial lenses. The pool cycles through these so verifiers fail
# a claim for different reasons rather than redundantly agreeing.
LENSES = [
    "Scrutinize every NUMBER, quantity, measurement, and statistic. "
    "Is any figure wrong, rounded misleadingly, or fabricated?",
    "Scrutinize every DATE, name, and ATTRIBUTION. Is any event misdated or "
    "credited to the wrong person, place, or organization?",
    "Check the claim against the SUPPLIED SOURCES and well-established fact. "
    "Does the evidence actually support it, or is it unsupported / contradicted?",
    "Look for OVER-CLAIMS and false specificity — absolutes, superlatives, or "
    "precise-sounding details that are not actually established.",
]

_SYSTEM = (
    "You are an adversarial fact-checker. Your job is to REFUTE the claim if it "
    "is at all possible to do so honestly. Apply the assigned lens. "
    "A refutation MUST cite specific contradicting evidence (a correct value, a "
    "source that disagrees, a known fact) — never refute without evidence. "
    "If the claim is solidly correct, say so. If you cannot tell, say uncertain. "
    'Return JSON: {"verdict": "refuted" | "supported" | "uncertain", '
    '"evidence": "one sentence citing the specific evidence", '
    '"confidence": 0.0-1.0}.'
)


def _verify_one(
    llm: LLM, claim: str, sources_text: str, lens: str
) -> dict[str, Any]:
    user = (
        f"LENS: {lens}\n\n"
        f"CLAIM TO REFUTE:\n{claim}\n\n"
        f"AVAILABLE SOURCES:\n{sources_text or '(none provided — use established fact)'}"
    )
    try:
        out = llm.json(_SYSTEM, user, max_tokens=1500)
    except Exception as exc:  # a dead verifier abstains rather than crashing the run
        return _no_answer(f"verifier error: {exc}")
    verdict = str(out.get("verdict", "")).lower() if isinstance(out, dict) else ""
    if verdict not in ("refuted", "supported", "uncertain"):
        return _no_answer("verifier error: the reply held no verdict")
    evidence = str(out.get("evidence") or "").strip()
    if verdict == "refuted" and not evidence:  # nothing was cited
        verdict = "uncertain"
    try:
        confidence = float(out.get("confidence") or 0.0)
    except (TypeError, ValueError):  # the verdict stands without it
        confidence = 0.0
    return {
        "verdict": verdict,
        "evidence": evidence,
        "confidence": confidence,
        "answered": True,
    }


def _no_answer(why: str) -> dict[str, Any]:
    """The vote of a check that gave no answer: labelled like "uncertain", counted apart."""
    return {"verdict": "uncertain", "evidence": why, "confidence": 0.0, "answered": False}


def _label(votes: list[dict[str, Any]]) -> str:
    refuted = sum(1 for v in votes if v["verdict"] == "refuted")
    supported = sum(1 for v in votes if v["verdict"] == "supported")
    n = len(votes)
    if refuted * 2 > n:  # majority refute
        return "red"
    if refuted > 0:  # contested — at least one skeptic drew blood
        return "yellow"
    if supported * 2 > n:  # majority affirm, none refute
        return "green"
    return "yellow"  # inconclusive / mostly uncertain


def verify_claim(
    claim: str, sources: list[dict[str, str]], llm: LLM, n_verifiers: int = 3
) -> dict[str, Any]:
    sources_text = "\n".join(
        f"- {s.get('title', '')}: {s.get('snippet', '')}" for s in sources
    )
    lenses = [LENSES[i % len(LENSES)] for i in range(n_verifiers)]
    votes = [_verify_one(llm, claim, sources_text, lens) for lens in lenses]
    label = _label(votes)
    # Evidence to surface: refuting evidence for red/yellow, supporting for green.
    if label == "green":
        shown = next((v["evidence"] for v in votes if v["verdict"] == "supported"), "")
    else:
        shown = next((v["evidence"] for v in votes if v["verdict"] == "refuted"), "")
    return {
        "claim": claim,
        "label": label,
        "evidence": shown,
        "votes": votes,
        "tally": {
            "refuted": sum(1 for v in votes if v["verdict"] == "refuted"),
            "supported": sum(1 for v in votes if v["verdict"] == "supported"),
            "uncertain": sum(1 for v in votes if v["verdict"] == "uncertain" and v["answered"]),
            "no_answer": sum(1 for v in votes if not v["answered"]),
        },
    }


def verify_claims(
    claims: list[str],
    sources: list[dict[str, str]],
    llm: LLM,
    n_verifiers: int = 3,
    max_workers: int = 8,
) -> list[dict[str, Any]]:
    """Verify every claim; claims run concurrently, verifiers within a claim serial."""
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(
            pool.map(lambda c: verify_claim(c, sources, llm, n_verifiers), claims)
        )
