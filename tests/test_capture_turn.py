from __future__ import annotations

from lapse.capture.langgraph import LapseCallbackHandler
from lapse.detect import detect
from lapse.model import Op, ResourceAccess


def _start(h, run_id, parent, name, account):
    h.on_tool_start({"name": name}, "", run_id=run_id, parent_run_id=parent,
                    inputs={"account": account})


def test_same_batch_shares_turn_later_batch_increments():
    h = LapseCallbackHandler()
    # batch 1 (parent "p1"): two parallel deposits
    _start(h, "a", "p1", "deposit", 1)
    _start(h, "b", "p1", "deposit", 1)
    # batch 2 (parent "p2"): a later turn
    _start(h, "c", "p2", "deposit", 1)
    trace = h.build_trace()
    turns = {e.id: e.turn for e in trace.events}
    assert turns == {"a": 0, "b": 0, "c": 1}


def test_cross_turn_not_flagged_same_turn_flagged():
    h = LapseCallbackHandler()
    _start(h, "a", "p1", "deposit", 1)
    _start(h, "b", "p1", "deposit", 1)   # same batch as a -> concurrent
    _start(h, "c", "p2", "deposit", 1)   # later turn -> ordered vs a,b
    trace = h.build_trace()
    for e in trace.events:                # give every event the same resource
        e.accesses = (ResourceAccess("tool://deposit/1", Op.WRITE, "test"),)
    races = detect(trace)
    # exactly the a/b same-turn pair races; c (a later turn) does not
    pairs = {frozenset((r.event_a_id, r.event_b_id)) for r in races}
    assert pairs == {frozenset(("a", "b"))}
