from __future__ import annotations

from pathlib import Path

from lapse.detect import detect
from lapse.model import trace_from_json
from lapse.resolve import resolve_trace


def test_examples_trace_exists_parses_and_races():
    p = Path("examples/trace.json")
    assert p.exists(), "examples/trace.json missing (referenced by .github/workflows/example-lapse.yml)"
    trace = trace_from_json(p.read_text())
    assert trace.events, "trace has no events"
    resolve_trace(trace)
    assert detect(trace), "examples/trace.json should contain at least one detectable race"
