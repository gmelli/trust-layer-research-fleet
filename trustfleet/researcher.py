"""Researcher agent — answers a question grounded in You.com's Research API.

Live path (when YOUCOM_API_KEY is set): sends the question to the You.com
**Research API** (Deep Research) — which runs multiple searches, reads through
sources, and returns a synthesized, inline-cited answer over live web content.
The researcher never answers from a stale training snapshot; the whole answer is
built over live, cited web content. The adversarial verifier pool then tries to
refute each claim it finds in *You.com's own Deep Research output*, and labels it.

Recorded path (--demo, or no key): recorded research, paid model calls. It loads
a fixture, so the pipeline runs on a fresh machine with no You.com credits.

You.com surface is configurable so it can be pinned to the workshop docs without
code changes:
  YOUCOM_API_KEY   your $100 hackathon credits (required for the live path)
  YOUCOM_BASE      default https://api.you.com
  YOUCOM_PATH      default /v1/research    (Deep Research endpoint)
  YOUCOM_EFFORT    default deep            (lite|standard|deep|exhaustive|frontier)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests

from .llm import LLM

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo_research.json"


def _youcom_research(question: str) -> dict[str, Any]:
    """Query the You.com Research API (Deep Research).

    Returns {answer, sources}. The Research API runs its own multi-search,
    read-and-synthesize loop and returns a cited answer, so this leg does the
    "deep research" and the local LLM is only a fallback synthesizer.
    """
    base = os.environ.get("YOUCOM_BASE", "https://api.you.com").rstrip("/")
    path = os.environ.get("YOUCOM_PATH", "/v1/research")
    effort = os.environ.get("YOUCOM_EFFORT", "deep")
    key = os.environ["YOUCOM_API_KEY"]
    resp = requests.post(
        f"{base}{path}",
        json={"input": question, "research_effort": effort},
        headers={"X-API-Key": key, "Content-Type": "application/json"},
        timeout=300,  # deep/exhaustive research is slow by design
    )
    resp.raise_for_status()
    data = resp.json()

    # Synchronous response nests the answer + sources under "output":
    #   {"output": {"content": "...", "content_type": "text", "sources": [...]},
    #    "warnings": [...]}
    out = data.get("output", data)  # tolerate a future flattened shape too

    answer = ""
    content = out.get("content")
    if isinstance(content, str):
        answer = content.strip()
    elif isinstance(content, dict):  # content_type == "object" (structured)
        answer = json.dumps(content).strip()

    sources: list[dict[str, str]] = []
    for s in out.get("sources", []):
        if isinstance(s.get("snippets"), list) and s["snippets"]:
            snippet = s["snippets"][0]
        else:
            snippet = s.get("snippet") or s.get("description") or ""
        sources.append(
            {
                "title": s.get("title", ""),
                "url": s.get("url", ""),
                "snippet": snippet,
            }
        )
    return {"answer": answer, "sources": sources}


def _synthesize(llm: LLM, question: str, sources: list[dict[str, str]]) -> str:
    """Fallback: compose a grounded answer from retrieved sources locally.

    Only used if the Research API returns sources but no synthesized content.
    """
    src_text = "\n".join(
        f"[{i + 1}] {s['title']} ({s['url']})\n{s['snippet']}"
        for i, s in enumerate(sources)
    )
    system = (
        "You are a research agent. Answer the user's question using ONLY the "
        "supplied web sources. Write 3-6 sentences of specific, factual prose. "
        "Do not hedge. Return JSON: {\"answer\": \"...\"}."
    )
    user = f"QUESTION:\n{question}\n\nSOURCES:\n{src_text}"
    out = llm.json(system, user, max_tokens=1500)
    return out["answer"].strip()


def research(question: str, llm: LLM, *, demo: bool = False) -> dict[str, Any]:
    """Return {question, answer, sources, mode}."""
    if demo or not os.environ.get("YOUCOM_API_KEY"):
        fixture = json.loads(FIXTURE.read_text())
        fixture["mode"] = "fixture"
        return fixture

    result = _youcom_research(question)
    answer = result["answer"] or _synthesize(llm, question, result["sources"])
    return {
        "question": question,
        "answer": answer,
        "sources": result["sources"],
        "mode": "live-youcom-research",
    }
