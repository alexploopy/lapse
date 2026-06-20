# Lapse

> *Lapse finds, provokes, reproduces, and explains **side-effect races in agent tool calls — at test time.** Nothing else.*

**`go test -race` for AI agents** — a dynamic race-condition detector for agent *side effects*.

When an LLM agent issues concurrent or retried tool calls that hit the same external
resource (a payment, a DB row, a file, an API entity) with no guaranteed ordering, the
result is silent corruption: **double charges, lost updates, duplicate records,
order-dependent outcomes**. These bugs pass every sequential test, are invisible to
LLM-as-judge evals, and usually surface only as a production incident.

Lapse finds them. The verdict is **purely algorithmic** — happens-before + serializability
theory, not a model's opinion. The only AI in the loop is *your* agent, which Lapse observes.

## What it does

- **Static detection** (`lapse report`): from a recorded trace, flags concurrent
  **write-write**, **lost-update**, **non-idempotent-retry**, and **write-skew** races
  with a TSan/Jepsen-style report. Output as `text`, `json`, `sarif` (CI code-scanning),
  or a self-contained `html` page.
- **The provoke engine** (`lapse provoke`): actively drives an agent's concurrent tool
  calls through *alternate interleavings* (probabilistic concurrency testing over a
  cooperative asyncio scheduler) to **force latent races out**, checks each outcome for
  **serializability**, and reports a **minimal, seed-reproducible** failing schedule.
  This catches races that didn't happen to occur in a single run — including write-skew,
  which a pairwise check provably cannot.
- **Resource model**: resolves each tool call's `(resource, read/write)` from declared
  `@reads`/`@writes` footprints, or by parsing HTTP (method+URL), SQL (verb+table), and
  filesystem (path+mode) arguments — falling back to a name heuristic.
- **Record/replay**: a tool-call **cassette** + a `deterministic(seed)` context pin
  tool results, RNG, and UUIDs so a captured run re-executes identically.
- **Integrations**: a **pytest plugin** (`assert_no_races(trace, allow=...)` to whitelist accepted races, plus a registered `lapse_known_race` marker),
  a composite **GitHub Action** (SARIF upload + CI gate), a **LangGraph** capture adapter,
  and a FastMCP-compatible **MCP recording middleware**.

## Scope

**In scope** — anything that helps a developer find, reproduce, or fix a side-effect race in a test or CI run:
- detecting write-write, lost-update, non-idempotent-retry, and write-skew anomalies
- provoking latent races by forcing alternate interleavings
- reproducing a race deterministically with a minimal seed
- reporting a clear, actionable, shareable finding

**Out of scope** — these are *not* Lapse features and will not be added:
- production monitoring or always-on APM
- agent output quality, agent eval, or red-teaming
- anything where an LLM judges a result (verdicts are purely algorithmic)
- rewriting or patching the user's agent

## Quick start (LangGraph)

```bash
pip install -e ".[langgraph]"     # Lapse + LangGraph (zero-config capture needs langchain-core)
lapse init                        # scaffold a runnable demo agent (lapse_demo.py)
lapse run lapse_demo.py           # capture the agent, detect + provoke races, print a report
# => RACE DETECTED: lost update  on tool://deposit/1   (and a PROVOKED minimal schedule)
#    Reproduce:  lapse replay .lapse/traces/trace.json --seed 2
```

Point `lapse run` at your own LangGraph script the same way — no code changes needed.

**Which integration do I use?**
- Running from the CLI (`lapse run`)? **Add nothing** — capture is automatic.
- In a pytest suite? Use the **`lapse_capture`** fixture and `assert_no_races(lapse_capture.build_trace())`.
- Programmatic / library use? Call `lapse.capture.install()` once, run your agent, then `handler.build_trace()`.
- **OpenAI Agents SDK** agents are captured the same zero-config way — `lapse run your_openai_agent.py`, the `lapse_capture` fixture, or `install()` — using `pip install -e ".[openai-agents]"` to pull in the SDK.

See [docs/usage.md](docs/usage.md) for the full wiring and a CI recipe.

## How it works

`capture → resolve → detect ↔ provoke/replay → report`

The detector builds a happens-before order over the agent's tool-call graph and flags
access-set conflicts among *concurrent* operations (and serialization cycles for
write-skew). The provoke engine goes further: it *executes* the agent under controlled
interleavings and asks whether the resulting state is explainable by any serial order —
the Jepsen/Antithesis move, applied to agents.

Lapse is a **dynamic bug-finder with false negatives**, not a sound prover — the same
contract as ThreadSanitizer. For soundness on a given tool, declare its footprint with
`@reads`/`@writes`.

## Evaluating Lapse (internal QA)

The `evaluation/` directory contains Lapse's **internal QA harness** — it measures
Lapse's own detection precision/recall against a ground-truth scenario library.
This is *not* a product feature; it is the self-test suite for the detector itself.

```bash
pip install -e ".[eval]"

# Deterministic, objective-only scoring (no API key needed)
python -m evaluation run --tier all --judge off --out scorecard.json

# CI gate: exits 66 if F1 < 0.95
python -m evaluation run --tier all --min-f1 0.95
```

The product test suite (`pytest`) is separate and does not require the `[eval]` extra:

```bash
pytest            # deterministic & offline (fast) — LLM tests excluded by default
pytest -m llm     # the LLM eval: real Cerebras calls (needs CEREBRAS_API_KEY; skips without)
pytest -m integration   # deterministic local-backend (sqlite/http) tests, no network
```

See [`evaluation/README.md`](evaluation/README.md) for the full internal QA guide.

## Known limitations

- Capture assigns one "turn" per LangGraph ToolNode batch and treats different turns as causally ordered. This is correct for a single sequential agent loop, but **concurrent multi-agent runs** (independent agents acting in parallel in one process) can be under-reported, since their batches get different turns. Multi-agent capture is future work.
- A **PROVOKED** finding means a lost-update interleaving exists in Lapse's abstract read/write model of the captured operations — a real ordering hazard — not a re-execution of your real side effects. Lapse never re-fires real effects.

## Status

Built milestone-by-milestone with full test coverage (the full test suite). See
`docs/superpowers/specs/` for the design and `docs/superpowers/plans/` for the
implementation plans.

## License

MIT.
