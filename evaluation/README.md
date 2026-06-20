# Lapse Eval — Internal QA Harness

> **This is Lapse's internal quality-assurance harness.** It measures Lapse's own
> detection precision/recall against a ground-truth scenario library. It is **not** part
> of the shipped product and is **not** a user-facing feature. Run it via
> `python -m evaluation` (see [Commands](#commands) below). End users of Lapse do not
> need this.

`python -m evaluation` scores Lapse's detection quality against a ground-truth scenario library.
It is the self-evaluation harness for the detector, not a general-purpose agent-eval tool.

## Installation

```bash
pip install -e ".[eval]"
```

The `[eval]` extra adds: `scikit-learn`, `hypothesis`, `langchain-cerebras`,
`langchain-core>=1.4.7`, and `python-dotenv`. Base lapse imports are unaffected —
scikit-learn and hypothesis are never imported in the core detection path.

## Scoring tracks

Two orthogonal tracks are computed for every run:

| Track | What it measures | Requires |
|---|---|---|
| **Objective** | F1 / precision / recall of race labels against ground truth | Nothing — fully offline |
| **Judge** | LLM-rated actionability of Lapse's reports (1–5 Likert) | `CEREBRAS_API_KEY` env var |

The two tracks are independent. You can run objective scoring on every CI push and
gate on it, then add judge scoring manually or in a nightly job.

## Tiers (M1)

M1 ships two scenario tiers:

| Tier | Description | Determinism |
|---|---|---|
| **curated** | Hand-crafted scenarios exercising all four race types | Fully deterministic |
| **mutation** | Auto-generated variants (hypothesis-based) | Deterministic with fixed seed |

*M2/M3 will add a real-framework tier (live agent execution) and cassette record/replay.*

## Sim tier (realistic banking)

`python -m evaluation run --tier sim` runs a real sqlite banking domain (deposits, transfers,
withdrawals, retries) under forced interleavings. Each scenario ships a racy and a safe
variant (safe = serialized via happens-before, or idempotency-keyed). An independent,
code-only **oracle** checks real harm — correct-serial state-diff and non-negative balances —
with no LLM involved.

The headline rigor metric is **`missed_harm`: the number of runs where the oracle saw real
harm but Lapse flagged no race. It must be 0** — Lapse must never stay silent on a run that
actually corrupted money. The sim tier is fully deterministic and runs in the default suite
(no network, no LLM). Live multi-agent and user-simulation layers arrive in Plans B and C.

### Real-LLM layer (advanced agents + user simulation)

The sim tier also runs a **real Cerebras LLM banking agent** (LangGraph, deposit/withdraw/transfer
tools) and an **LLM user-simulator** that turns customer personas into agent workloads — "how a
developer's real agent product behaves." Live runs are recorded into JSON cassettes
(`lapse/eval/sim/cassettes/`); the default suite **replays** them deterministically (scripted model
node, no LLM) so the framework scenarios score offline. Live tests carry the `llm` marker
(`pytest -m llm`, needs `CEREBRAS_API_KEY`); the `framework` block of the sim scorecard reports
FP/FN + `missed_harm` over the replayed cassettes. Because LangGraph's ToolNode serializes a batch,
a racy run is flagged `POTENTIAL` (a real latent race that this serialization didn't trigger);
deterministic harm manifestation lives in the scheduler-driven scenarios above.

## Judge firewall

The LLM judge (Cerebras) is behind an explicit `--judge on` flag and is **never**
involved in computing F1/precision/recall. This means:

- CI gates (`--min-f1`) are always reproducible and cost-free.
- The judge can be run separately, or skipped entirely for purely objective evaluation.
- Secrets (`CEREBRAS_API_KEY`) are read from the environment, never hard-coded.

## Running the tests (deterministic vs LLM)

The test suite is split by a pytest marker so the LLM eval is separated from the
deterministic tests — develop and test the program offline, run the LLM eval on demand.

```bash
# Default: deterministic & offline. Excludes every LLM test. Fast (~2s).
pytest

# The LLM eval only: tests that call the real Cerebras API.
# Pass with CEREBRAS_API_KEY set (env or .env); skip without it. Retries on 429.
pytest -m llm

# Deterministic end-to-end tests against real local backends (sqlite/http); no network.
pytest -m integration
```

- `llm` marker → nondeterministic, network-bound (excluded by default via `addopts = -m 'not llm'`).
- `integration` marker → deterministic local backends, included in the default run.
- `--strict-markers` is on, so an unregistered marker is an error (typo guard).

## Commands

```bash
# Deterministic, objective only — no API key needed
python -m evaluation run --tier all --judge off --out scorecard.json

# Add LLM-judge actionability scoring (needs CEREBRAS_API_KEY)
python -m evaluation run --tier curated --judge on

# CI gate: exit 66 if F1 < 0.95
python -m evaluation run --tier all --min-f1 0.95

# Show scores for a previously saved scorecard (default: markdown)
python -m evaluation score scorecard.json

# Re-render as HTML or JSON
python -m evaluation score scorecard.json --format html
python -m evaluation score scorecard.json --format json
```

Exit codes: `0` = pass, `66` = threshold not met (same as `lapse provoke` on race found).

## Scorecard output

`python -m evaluation run` writes a `Scorecard` JSON with:

- `objective`: `ObjectiveScore` (F1, precision, recall, per-anomaly breakdown, per-backend breakdown)
- `judge`: `JudgeScore` (mean actionability, raw ratings) — present only when `--judge on`
- `tier`, `timestamp`, `seed`

The `--out` flag specifies the output file. Without it, the scorecard is printed to stdout.
