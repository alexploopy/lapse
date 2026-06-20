from __future__ import annotations
import pytest
pytest.importorskip("agents")

import agents
from agents.tracing import function_span, trace
from lapse.capture.openai_agents import LapseTracingProcessor
from lapse.capture.recorder import Recorder
from lapse.detect import detect
from lapse.resolve import resolve_trace

pytestmark = pytest.mark.integration


def test_real_function_spans_are_captured():
    rec = Recorder()
    try:
        # ONLY our processor -> no default backend exporter -> fully offline.
        agents.set_trace_processors([LapseTracingProcessor(rec)])
        with trace("lapse-test"):
            with function_span(name="deposit", input='{"account": 1, "amount": 10}') as s1:
                s1.span_data.output = "ok"
            with function_span(name="deposit", input='{"account": 1, "amount": 20}') as s2:
                s2.span_data.output = "ok"
    finally:
        agents.set_trace_processors([])   # restore to a clean state for other tests
    tr = rec.build_trace()
    assert [e.tool_name for e in tr.events] == ["deposit", "deposit"]
    assert tr.events[0].args == {"account": 1, "amount": 10}
    resolve_trace(tr)
    assert detect(tr)   # two writes to account 1 in one turn -> a race (POTENTIAL or OBSERVED)
