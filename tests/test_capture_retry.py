from __future__ import annotations

from lapse.capture.langgraph import LapseCallbackHandler
from lapse.detect import detect
from lapse.model import Anomaly
from lapse.resolve import resolve_trace


def _start(h, run_id, parent, name, args):
    h.on_tool_start({"name": name}, "", run_id=run_id, parent_run_id=parent, inputs=args)


def test_refire_after_error_is_linked_as_retry():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "charge", {"customer": 1, "amount": 50})
    h.on_tool_error(RuntimeError("timeout"), run_id="o")
    _start(h, "r", "p2", "charge", {"customer": 1, "amount": 50})  # re-fire, same args
    h.on_tool_end("ok", run_id="r")
    trace = h.build_trace()
    retry = next(e for e in trace.events if e.id == "r")
    assert retry.retry_of == "o"


def test_refire_produces_non_idempotent_retry_anomaly():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "charge", {"customer": 1})
    h.on_tool_error(RuntimeError("timeout"), run_id="o")
    _start(h, "r", "p2", "charge", {"customer": 1})
    h.on_tool_end("ok", run_id="r")
    trace = h.build_trace()
    resolve_trace(trace)
    assert any(x.anomaly is Anomaly.NON_IDEMPOTENT_RETRY for x in detect(trace))


def test_distinct_args_are_not_a_retry():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "charge", {"customer": 1})
    h.on_tool_error(RuntimeError("x"), run_id="o")
    _start(h, "r", "p2", "charge", {"customer": 2})   # different customer -> not a retry
    trace = h.build_trace()
    assert next(e for e in trace.events if e.id == "r").retry_of is None


def test_successful_retry_does_not_link_a_later_independent_call():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "charge", {"customer": 1})
    h.on_tool_error(RuntimeError("timeout"), run_id="o")
    _start(h, "r", "p2", "charge", {"customer": 1})
    h.on_tool_end("ok", run_id="r")            # retry succeeds -> consumes the armed key
    # a later, legitimate identical call must NOT be flagged as a retry
    _start(h, "r2", "p3", "charge", {"customer": 1})
    h.on_tool_end("ok", run_id="r2")
    events = {e.id: e for e in h.build_trace().events}
    assert events["r"].retry_of == "o"          # the immediate re-fire IS a retry
    assert events["r2"].retry_of is None         # the later independent call is NOT


def test_explicit_retry_tag_links_even_after_success():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "charge", {"customer": 1})
    h.on_tool_end("ok", run_id="o")            # original SUCCEEDED on the server
    # framework re-fires the same tool, marked as a retry attempt
    h.on_tool_start({"name": "charge"}, "", run_id="r", parent_run_id="p2",
                    inputs={"customer": 1}, tags=["retry:attempt_2"])
    h.on_tool_end("ok", run_id="r")
    events = {e.id: e for e in h.build_trace().events}
    assert events["r"].retry_of == "o"


def test_retry_metadata_attempt_count_links_after_success():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "pay", {"invoice": 7})
    h.on_tool_end("ok", run_id="o")
    h.on_tool_start({"name": "pay"}, "", run_id="r", parent_run_id="p2",
                    inputs={"invoice": 7}, metadata={"retry_attempt": 2})
    trace = h.build_trace()
    assert next(e for e in trace.events if e.id == "r").retry_of == "o"


def test_success_refire_without_retry_signal_is_not_a_retry():
    h = LapseCallbackHandler()
    _start(h, "o", "p1", "charge", {"customer": 1})
    h.on_tool_end("ok", run_id="o")
    _start(h, "r", "p2", "charge", {"customer": 1})   # identical, but NO retry signal
    h.on_tool_end("ok", run_id="r")
    assert next(e for e in h.build_trace().events if e.id == "r").retry_of is None
