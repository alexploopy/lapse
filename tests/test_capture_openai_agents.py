from __future__ import annotations

from lapse.capture.openai_agents import LapseTracingProcessor, _parse_args
from lapse.capture.recorder import Recorder
from lapse.detect import detect
from lapse.resolve import resolve_trace


class _FnData:
    type = "function"
    def __init__(self, name, inp, out=None):
        self.name, self.input, self.output = name, inp, out


class _Span:
    def __init__(self, span_id, parent_id, data):
        self.span_id, self.parent_id, self.span_data = span_id, parent_id, data
        self.error = None


def _fn_span(sid, pid, name, inp, out=None):
    return _Span(sid, pid, _FnData(name, inp, out))


def test_parse_args_handles_json_and_garbage():
    assert _parse_args('{"customer": 1}') == {"customer": 1}
    assert _parse_args(None) == {}
    assert _parse_args("not json") == {}
    assert _parse_args('[1,2]') == {}          # non-dict JSON -> {}


def test_two_concurrent_function_spans_same_parent_are_one_turn():
    r = Recorder()
    p = LapseTracingProcessor(r)
    p.on_span_start(_fn_span("s1", "turn1", "deposit", '{"account": 1, "amount": 10}'))
    p.on_span_start(_fn_span("s2", "turn1", "deposit", '{"account": 1, "amount": 20}'))
    p.on_span_end(_fn_span("s1", "turn1", "deposit", '{"account": 1, "amount": 10}', "ok"))
    p.on_span_end(_fn_span("s2", "turn1", "deposit", '{"account": 1, "amount": 20}', "ok"))
    trace = r.build_trace()
    assert {e.id for e in trace.events} == {"s1", "s2"}
    assert trace.events[0].turn == trace.events[1].turn == 0
    assert trace.events[0].tool_name == "deposit"
    resolve_trace(trace)
    assert detect(trace)   # two concurrent writes to account 1 -> a race


def test_non_function_span_is_ignored():
    r = Recorder()
    p = LapseTracingProcessor(r)

    class _Other:
        type = "generation"
    p.on_span_start(_Span("g1", "turn1", _Other()))
    p.on_span_end(_Span("g1", "turn1", _Other()))
    assert r.build_trace().events == []


def test_malformed_input_yields_empty_args_no_crash():
    r = Recorder()
    p = LapseTracingProcessor(r)
    p.on_span_start(_fn_span("s1", "t", "ping", "<<bad>>"))
    p.on_span_end(_fn_span("s1", "t", "ping", "<<bad>>", "ok"))
    ev = r.build_trace().events[0]
    assert ev.args == {} and ev.result == "ok"


def test_span_error_records_error():
    r = Recorder()
    p = LapseTracingProcessor(r)
    p.on_span_start(_fn_span("s1", "t", "charge", '{"customer": 1}'))
    errspan = _fn_span("s1", "t", "charge", '{"customer": 1}')
    errspan.error = "card_declined"
    p.on_span_end(errspan)
    ev = r.build_trace().events[0]
    assert ev.error == "card_declined"
