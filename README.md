# Trust-Layer Research Fleet

> **No research claim ships unverified.** A multi-agent pipeline that answers a
> question via the **You.com Deep Research API**, then makes a pool of
> **adversarial verifier agents refute every claim before accepting it** —
> **🟢 green / 🟡 yellow / 🔴 red per claim**, with the evidence that killed the reds.

Built at the **You.com Agentic Hackathon @ AWS Builder Loft**, 2026-07-24 · Track: **Multi-Agent Systems**.

---

## The problem

Research agents built on search APIs hallucinate, and the reader can't tell a
grounded claim from an invented one. For a Deep-Research API company, *"can the
agents built on us be trusted?"* is the existential question. So this makes
verification a **first-class, visible output** instead of an afterthought.

## How it works

```
question
   → researcher agent      (You.com Deep Research API — live web, not a training snapshot)
   → claim extraction      (answer → atomic, independently checkable claims)
   → adversarial verifier pool   (N agents PER claim, each prompted to REFUTE, each a distinct lens)
   → per-claim label       🟢 survives / 🟡 contested / 🔴 refuted   + the evidence
```

The twist: the verifiers are prompted to **disagree**, and a refutation only
counts if it **cites specific contradicting evidence**. A false claim has to
survive a firing squad of skeptics to be shown green. This is refutation-as-an-
**acceptance gate**, not post-hoc RAG.

Each verifier gets a **different lens** — one scrutinizes numbers, one dates and
attributions, one checks the cited sources, one hunts over-claims — so claims
fail for different reasons instead of the pool redundantly agreeing.

## Run it — the reproducible proof

Set up:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# the reasoning backend, see below
export ANTHROPIC_API_KEY=...
```

**The demo makes paid calls on your Anthropic account**, about 25 for 8 claims.
It reads recorded research, so it needs no You.com key, but it does need the
internet. A trap fact flips to RED, live:

```bash
python run.py --demo
```

**Live research costs more:** one paid You.com research call and many paid Claude
calls, over 100 in the recorded run (42 claims, 3 verifiers each). Without a
You.com key it answers from the recorded research, whatever you ask.

```bash
export YOUCOM_API_KEY=...
python run.py --question "Give me a briefing on the James Webb Space Telescope."
```

`demo/run_live.sh` does one live run, at the same cost, and reads the keys from
`.env`: after the setup above, `cp -n .env.example .env` (it keeps a `.env` you
already have) and fill in both keys. It
writes its output over `demo/live_run.txt`, also when the run fails. Then:

```bash
bash demo/run_live.sh
```

### What the demo shows

The demo fixture contains one deliberately planted false claim (the Eiffel
Tower's height). In a real run the pool flips it to **🔴 RED** — and, in
testing, also caught a *second, unplanted* error in the same answer. That's the
point: the gate finds what a human reader would miss.

```
3. 🔴  RED   (refute 3 / support 0 / unsure 0)
     The Eiffel Tower stands 450 metres tall.
     ↳ refuted by: The Eiffel Tower is about 330 m tall including antennas, not 450 metres.

6 green   0 yellow   2 red   —   no claim shipped unverified.
```

## The reasoning backend is pluggable

The verifier pool and the researcher's synthesis step run on a pluggable LLM
backend:

- **Default: Anthropic** (`claude-opus-5` via the official SDK). This is the
  only key `python run.py --demo` needs.
- **OpenAI-compatible** endpoints via `TRUSTFLEET_LLM_BACKEND=openai` +
  `TRUSTFLEET_LLM_BASE_URL`. Point it at **Parasail's grounded-inference cloud**
  to run open-weight verifiers there instead. (Set the base URL + `PARASAIL_API_KEY`
  + `TRUSTFLEET_LLM_MODEL`, without which it asks for `gpt-4o-mini`, a model
  OpenAI shuts down on January 14, 2027; no key was bundled, so this path is
  config-ready, not hard-wired.)

See `.env.example` for every knob.

## Why it scores (judging-criteria map)

| Criterion | This project |
|---|---|
| Innovation 25% | Adversarial refutation as an **acceptance gate** over Deep Research — not generic RAG |
| Technical 25% | Multi-agent verifier architecture, distinct-lens pool, concurrent verification, pluggable backend, one-command run |
| Impact 20% | Hallucination / trust — the search-API's own core problem |
| UX 15% | 🟢 / 🟡 / 🔴 per claim with refuting evidence, readable at a glance |
| Presentation 15% | This repo runs from a fresh checkout; the demo needs no You.com credits |

## Architecture (files)

| File | Role |
|---|---|
| `run.py` | one-command entrypoint |
| `trustfleet/researcher.py` | You.com-grounded researcher (+ recorded fixture) |
| `trustfleet/claims.py` | claim extraction |
| `trustfleet/verifiers.py` | **adversarial verifier pool + green/yellow/red gate** |
| `trustfleet/pipeline.py` | orchestration |
| `trustfleet/llm.py` | pluggable backend (Anthropic default, OpenAI-compatible/Parasail) |
| `trustfleet/render.py` | terminal report |
| `fixtures/demo_research.json` | recorded research for the `--demo` run |
| `demo/` | 90-second demo script + runner |

## Provenance

You.com Agentic Hackathon, AWS Builder Loft, San Francisco, 2026-07-24. Solo — Gabor Melli.

## License

MIT — see `LICENSE`.
