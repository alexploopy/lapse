from __future__ import annotations

from lapse.hb import HappensBefore, intervals_overlap_or_unknown
from lapse.model import Event, Trace


def _ev(id, t_start=0.0, t_end=0.0, parent_id="root"):
    return Event(id=id, tool_name="t", parent_id=parent_id, t_start=t_start, t_end=t_end)


def test_concurrent_is_pure_happens_before_regardless_of_timing():
    # disjoint intervals no longer suppress concurrency — timing only affects confidence
    a = _ev("a", t_start=1.0, t_end=2.0)
    b = _ev("b", t_start=3.0, t_end=4.0)
    hb = HappensBefore(Trace(events=[a, b]))
    assert hb.concurrent("a", "b") is True


def test_hb_ordered_is_not_concurrent():
    a = _ev("a", t_start=1.0, t_end=9.0)
    c = _ev("c", t_start=2.0, t_end=3.0, parent_id="a")
    hb = HappensBefore(Trace(events=[a, c]))
    assert hb.concurrent("a", "c") is False


def test_intervals_overlap_or_unknown_helper():
    assert intervals_overlap_or_unknown(_ev("a"), _ev("b")) is True          # unset
    assert intervals_overlap_or_unknown(_ev("a", 1, 2), _ev("b", 3, 4)) is False  # disjoint
    assert intervals_overlap_or_unknown(_ev("a", 1, 3), _ev("b", 2, 4)) is True   # overlap
