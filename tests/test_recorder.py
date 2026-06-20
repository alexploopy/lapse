from __future__ import annotations

from lapse.capture.recorder import Recorder
from lapse.model import DEFAULT_AGENT_ID


def test_turn_stamped_per_parent_first_seen():
    r = Recorder()
    r.start("a", "charge", {"customer": 1}, parent_id="t1")
    r.start("b", "charge", {"customer": 2}, parent_id="t1")   # same parent -> same turn
    r.start("c", "charge", {"customer": 3}, parent_id="t2")   # new parent -> next turn
    ev = {e.id: e for e in r.build_trace().events}
    assert ev["a"].turn == ev["b"].turn == 0
    assert ev["c"].turn == 1
    assert ev["a"].agent_id == DEFAULT_AGENT_ID


def test_build_trace_preserves_start_order():
    r = Recorder()
    for i in ("a", "b", "c"):
        r.start(i, "t", {}, parent_id="p")
    assert [e.id for e in r.build_trace().events] == ["a", "b", "c"]


def test_end_sets_result_and_clears_errored():
    r = Recorder()
    r.start("a", "charge", {"x": 1}, parent_id="p")
    r.end("a", "ok")
    ev = r.build_trace().events[0]
    assert ev.result == "ok" and ev.error is None and ev.t_end > 0


def test_error_path_records_error():
    r = Recorder()
    r.start("a", "charge", {"x": 1}, parent_id="p")
    r.error("a", RuntimeError("boom"))
    ev = r.build_trace().events[0]
    assert ev.error == "boom"


def test_retry_links_only_on_explicit_signal_after_success():
    r = Recorder()
    r.start("o", "charge", {"customer": 1}, parent_id="t1")
    r.end("o", "ok")                                   # original succeeded
    r.start("r", "charge", {"customer": 1}, parent_id="t2", retry_signal=True)
    r.end("r", "ok")
    ev = {e.id: e for e in r.build_trace().events}
    assert ev["r"].retry_of == "o"


def test_no_retry_without_signal():
    r = Recorder()
    r.start("o", "charge", {"customer": 1}, parent_id="t1")
    r.end("o", "ok")
    r.start("r", "charge", {"customer": 1}, parent_id="t2")   # no signal
    r.end("r", "ok")
    ev = {e.id: e for e in r.build_trace().events}
    assert ev["r"].retry_of is None


def test_error_then_retry_links_via_errored_map():
    r = Recorder()
    r.start("o", "charge", {"customer": 1}, parent_id="t1")
    r.error("o", RuntimeError("timeout"))
    r.start("r", "charge", {"customer": 1}, parent_id="t2")   # no explicit signal needed: errored path
    ev = {e.id: e for e in r.build_trace().events}
    assert ev["r"].retry_of == "o"
