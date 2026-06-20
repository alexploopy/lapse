from __future__ import annotations

from lapse.model import Event, Trace
from lapse.hb import HappensBefore


def _ev(id, parent_id=None):
    return Event(id=id, tool_name="t", parent_id=parent_id)


def test_sibling_tool_calls_are_concurrent():
    # turn "t1" spawns two parallel tool calls a and b
    trace = Trace(events=[_ev("t1"), _ev("a", parent_id="t1"), _ev("b", parent_id="t1")])
    hb = HappensBefore(trace)
    assert hb.concurrent("a", "b") is True
    assert hb.happens_before("a", "b") is False


def test_ancestor_happens_before_descendant():
    trace = Trace(events=[_ev("t1"), _ev("a", parent_id="t1"), _ev("c", parent_id="a")])
    hb = HappensBefore(trace)
    assert hb.happens_before("t1", "a") is True
    assert hb.happens_before("a", "c") is True
    assert hb.happens_before("t1", "c") is True  # transitive
    assert hb.concurrent("a", "c") is False


def test_separate_subtrees_are_concurrent():
    trace = Trace(events=[_ev("a", parent_id="x"), _ev("b", parent_id="y")])
    hb = HappensBefore(trace)
    assert hb.concurrent("a", "b") is True


def test_event_not_concurrent_with_itself():
    trace = Trace(events=[_ev("a")])
    hb = HappensBefore(trace)
    assert hb.concurrent("a", "a") is False
