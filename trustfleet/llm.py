"""Pluggable LLM backend for the fleet.

Default backend is Anthropic (official `anthropic` SDK). An OpenAI-compatible
backend covers OpenAI and any OpenAI-API-compatible endpoint — including
Parasail's grounded-inference cloud — by pointing `TRUSTFLEET_LLM_BASE_URL` at it.

Selection (env):
  TRUSTFLEET_LLM_BACKEND   anthropic | openai        (default: anthropic)
  TRUSTFLEET_LLM_MODEL     model id                  (default per backend)
  TRUSTFLEET_LLM_BASE_URL  base url for openai backend (e.g. Parasail endpoint)
  TRUSTFLEET_LLM_EFFORT    low | medium | high        (anthropic; default: low)

Every call returns parsed JSON. The prompt asks for JSON and we parse
defensively, so the same backend contract holds whichever provider answers.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

DEFAULT_ANTHROPIC_MODEL = "claude-opus-5"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


def _extract_json(text: str) -> Any:
    """Parse JSON from a model response, tolerating code fences / preamble."""
    text = text.strip()
    # Strip ```json ... ``` fences if present.
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to the first balanced {...} or [...] block.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError(f"Could not parse JSON from model output:\n{text[:500]}")


class LLM:
    """Thin JSON-returning wrapper over the configured backend."""

    def __init__(self) -> None:
        self.backend = os.environ.get("TRUSTFLEET_LLM_BACKEND", "anthropic").lower()
        self.effort = os.environ.get("TRUSTFLEET_LLM_EFFORT", "low").lower()
        if self.backend == "anthropic":
            self.model = os.environ.get("TRUSTFLEET_LLM_MODEL", DEFAULT_ANTHROPIC_MODEL)
            self._init_anthropic()
        elif self.backend in ("openai", "parasail"):
            self.backend = "openai"
            self.model = os.environ.get("TRUSTFLEET_LLM_MODEL", DEFAULT_OPENAI_MODEL)
            self._init_openai()
        else:
            raise ValueError(f"Unknown TRUSTFLEET_LLM_BACKEND: {self.backend}")

    # -- backends ---------------------------------------------------------

    def _init_anthropic(self) -> None:
        try:
            from anthropic import Anthropic
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "anthropic SDK not installed. `pip install -r requirements.txt`"
            ) from exc
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is not set (see .env.example).")
        self._client = Anthropic()

    def _init_openai(self) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "openai SDK not installed. `pip install -r requirements.txt`"
            ) from exc
        kwargs: dict[str, Any] = {}
        base_url = os.environ.get("TRUSTFLEET_LLM_BASE_URL")
        if base_url:
            kwargs["base_url"] = base_url
        # Parasail / other OpenAI-compatible hosts read PARASAIL_API_KEY if present.
        api_key = os.environ.get("PARASAIL_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if api_key:
            kwargs["api_key"] = api_key
        self._client = OpenAI(**kwargs)

    # -- public API -------------------------------------------------------

    def label(self) -> str:
        """Human-readable backend/model label for the demo header."""
        return f"{self.backend}:{self.model}"

    def json(self, system: str, user: str, max_tokens: int = 3000) -> Any:
        """Send a system+user prompt, return parsed JSON."""
        if self.backend == "anthropic":
            return self._json_anthropic(system, user, max_tokens)
        return self._json_openai(system, user, max_tokens)

    def _json_anthropic(self, system: str, user: str, max_tokens: int) -> Any:
        resp = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            output_config={"effort": self.effort},
            messages=[{"role": "user", "content": user}],
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("Model refused the request (safety classifier).")
        text = "".join(
            getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text"
        )
        return _extract_json(text)

    def _json_openai(self, system: str, user: str, max_tokens: int) -> Any:
        resp = self._client.chat.completions.create(
            model=self.model,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return _extract_json(resp.choices[0].message.content or "")
