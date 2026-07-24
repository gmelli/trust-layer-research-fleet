"""Claim extraction — split a research answer into atomic factual claims.

Each claim is a single, independently checkable assertion. Vague or purely
subjective sentences are dropped so the verifier pool only judges facts.
"""

from __future__ import annotations

from .llm import LLM

_SYSTEM = (
    "You extract atomic factual claims from a research answer. "
    "A claim is a single, self-contained, independently checkable assertion "
    "(a number, date, attribution, location, or event). Split compound "
    "sentences. Rewrite each claim to stand alone (resolve pronouns). Drop "
    "purely subjective or non-factual statements. "
    'Return JSON: {"claims": ["...", "..."]}.'
)


def extract_claims(answer: str, llm: LLM) -> list[str]:
    out = llm.json(_SYSTEM, f"ANSWER:\n{answer}", max_tokens=2000)
    claims = out.get("claims", [])
    return [c.strip() for c in claims if isinstance(c, str) and c.strip()]
