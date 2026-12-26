# You.com Agentic Hackathon — Submission

*Paste into the official form by 6:25 PM. Optimized for the 6:25→7:00 triage.*

**PROJECT NAME:** Trust-Layer Research Fleet

**TRACK:** Multi-Agent Systems

**REPO:** https://github.com/gmelli/trust-layer-research-fleet — runs end-to-end from a single command.

**ONE-LINER:** A multi-agent research pipeline where no claim ships unverified —
a researcher agent answers via the You.com Deep Research API, then a pool of
adversarial verifier agents refutes each claim before it's accepted. Output is
🟢 green / 🟡 yellow / 🔴 red per claim, with the evidence that killed the reds.

**PROBLEM (Impact 20%):** Research agents built on search APIs hallucinate, and
the user can't tell which claims are grounded and which are invented. For a
Deep-Research API company, "can the agents built on us be trusted?" is the
existential question — so verification shouldn't be an afterthought, it should
be a first-class, visible output.

**WHAT IT DOES:**
- Answers a research question with live-grounded content via the You.com Deep
  Research API (not a stale training snapshot).
- Extracts each factual claim and hands it to a pool of adversarial verifiers,
  each given a distinct lens (numbers, dates/attribution, source agreement,
  over-claims).
- Labels every claim 🟢 (survives refutation) / 🟡 (contested) / 🔴 (refuted),
  and shows the refuting evidence.

**NOVEL API USE (Innovation 25%):** The You.com Deep Research API is used inside
an adversarial verify-before-accept loop — refutation as an acceptance GATE, not
post-hoc RAG. The verifiers are prompted to DISAGREE and must cite specific
contradicting evidence, so a false claim has to survive a firing squad to be
shown green. The reasoning backend is pluggable — Anthropic by default, and
Parasail's grounded-inference cloud via an OpenAI-compatible endpoint.

**ARCHITECTURE (Technical 25%):** question → researcher agent (You.com Deep
Research) → claim extraction → adversarial verifier pool (N agents per claim,
each independently tries to refute, concurrently) → per-claim 🟢/🟡/🔴 + evidence.
Multi-agent, modular, pluggable LLM backend, one-command runnable.

**IMPACT / USE CASE:** Fact-checked research briefings, due-diligence,
market/competitor research — anywhere a wrong "fact" in an AI answer is expensive.

**DEMO (UX 15%):** 90 seconds — watch a plausible-but-false claim get flipped to
🔴 RED live, with the true claims staying 🟢 GREEN. Runs from a recorded
research fixture, so the demo needs no You.com credits; the model calls are live and paid.

**TEAM:** Solo — Gabor Melli.

---

## Rubric self-check
- [x] Innovation — adversarial-gate twist is explicit in the one-liner (not generic RAG)
- [x] Technical — multi-agent architecture is legible in the repo (`trustfleet/verifiers.py`)
- [x] Impact — real, plausible problem stated in one line
- [x] UX — 🟢/🟡/🔴 output reads at a glance
- [x] Presentation — repo runs from one command on a fresh machine (`python run.py --demo`)
