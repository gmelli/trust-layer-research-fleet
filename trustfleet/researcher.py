"""Researcher agent — answers a question grounded in You.com retrieval.

Live path (when YOUCOM_API_KEY is set): retrieves web results via the You.com
API, then synthesizes a grounded answer with inline source attribution using
the configured LLM. This is the "Deep Research" leg — the researcher never
answers from a stale training snapshot; every answer is built over live,
cited web content.

Offline path (--demo, or no key): loads a recorded research fixture so the
whole pipeline is demo-complete on a fresh machine with no live credits.

You.com endpoint is configurable so the exact API surface can be pinned to the
workshop docs without code changes:
  YOUCOM_API_KEY   your $100 hackathon credits
  YOUCOM_BASE      default https://api.ydc-index.io
  YOUCOM_PATH      default /search   (search retrieval endpoint)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests

from .llm import LLM

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo_research.json"


def _youcom_search(question: str, num: int = 8) -> list[dict[str, str]]:
    """Retrieve web results from the You.com API. Returns [{title,url,snippet}]."""
    base = os.environ.get("YOUCOM_BASE", "https://api.ydc-index.io").rstrip("/")
    path = os.environ.get("YOUCOM_PATH", "/search")
    key = os.environ["YOUCOM_API_KEY"]
    resp = requests.get(
        f"{base}{path}",
        params={"query": question, "num_web_results": num},
        headers={"X-API-Key": key},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    sources: list[dict[str, str]] = []
    # You.com Search returns hits under "hits"; each hit has snippets/description.
    for hit in data.get("hits", data.get("results", []))[:num]:
        snippet = ""
        if isinstance(hit.get("snippets"), list) and hit["snippets"]:
            snippet = hit["snippets"][0]
        else:
            snippet = hit.get("description") or hit.get("snippet") or ""
        sources.append(
            {
                "title": hit.get("title", ""),
                "url": hit.get("url", ""),
                "snippet": snippet,
            }
        )
    return sources


def _synthesize(llm: LLM, question: str, sources: list[dict[str, str]]) -> str:
    """Compose a grounded answer from retrieved sources."""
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

    sources = _youcom_search(question)
    answer = _synthesize(llm, question, sources)
    return {
        "question": question,
        "answer": answer,
        "sources": sources,
        "mode": "live-youcom",
    }
