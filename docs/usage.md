# Using Lapse with LangChain / LangGraph and OpenAI Agents SDK

**OpenAI Agents SDK** agents are captured the same zero-config way as LangGraph agents.
Install the extra (`pip install -e ".[openai-agents]"`) and use `lapse run your_openai_agent.py`,
the `lapse_capture` fixture, or `install()` — no other code changes needed.

## 1. CLI (zero-config)

`lapse run your_agent.py` installs a capture hook process-wide (no per-graph edits),
runs your script, and reports detected + provoked races. Persisted trace: `--out trace.json`.

## 2. pytest

```python
from lapse.pytest_plugin import assert_no_races

def test_agent_has_no_races(lapse_capture):
    my_app.invoke({"messages": [...]})          # captured automatically by the fixture
    assert_no_races(lapse_capture.build_trace(), allow={"write-skew"})  # allow= whitelists accepted races
```

## 3. Programmatic

```python
from lapse.capture import install
from lapse.detect import detect
from lapse.resolve import resolve_trace

handler = install()                 # attach capture to all LangChain/LangGraph runs
my_app.invoke(...)
trace = handler.build_trace()
resolve_trace(trace)
races = detect(trace)
```

## 4. CI (GitHub Actions)

Produce a trace in the job, then gate on it. Two options:

```yaml
# Option A — run a committed agent script and gate on the exit code (66 = race found)
- run: pip install -e ".[langgraph]"
- run: lapse run path/to/your_agent.py --out trace.json   # exits 66 on a race

# Option B — capture in a pytest test (fails the build if assert_no_races raises)
- run: pytest tests/test_agent_races.py
```

Lapse also emits SARIF (`lapse report trace.json --format sarif`) for code-scanning upload,
and the repo ships a composite Action (`action.yml`) that analyzes a committed trace JSON.

## Sharpening resource identity

The heuristic infers a resource id from the tool name/args. For multi-resource tools
(e.g. `transfer`) or to silence a false positive on a commutative tool, declare footprints:
`@reads("db://orders/{id}")`, `@writes("db://orders/{id}")`, `@commutative("db://log")`.
