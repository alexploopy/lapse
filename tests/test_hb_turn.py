from __future__ import annotations

from lapse.detect import detect
from lapse.hb import HappensBefore
from lapse.model import Event, Op, ResourceAccess, Trace


def _ev(id, turn=None, parent_id="root"):
    return Event(id=id, tool_name="t", parent_id=parent_id, turn=turn)


def test_same_turn_siblings_are_concurrent():
    hb = HappensBefore(Trace(events=[_ev("a", turn=0), _ev("b", turn=0)]))
    assert hb.concurrent("a", "b") is True


def test_different_turns_are_ordered_not_concurrent():
    hb = HappensBefore(Trace(events=[_ev("a", turn=0), _ev("b", turn=1)]))
    assert hb.concurrent("a", "b") is False


def test_turn_none_falls_back_to_pure_hb():
    # no turn info -> today's behavior: HB-unordered siblings are concurrent
    hb = HappensBefore(Trace(events=[_ev("a"), _ev("b")]))
    assert hb.concurrent("a", "b") is True


def _w(id, turn, resource="db://acct/1"):
    return Event(id=id, tool_name="charge", parent_id="root", turn=turn,
                 accesses=(ResourceAccess(resource, Op.WRITE, "test"),))


def test_detect_ignores_cross_turn_writes():
    # same resource written in two different turns -> causally ordered -> NOT a race
    assert detect(Trace(events=[_w("a", 0), _w("b", 1)])) == []


def test_detect_flags_same_turn_writes():
    races = detect(Trace(events=[_w("a", 0), _w("b", 0)]))
    assert len(races) == 1
