from __future__ import annotations

from lapse.detect import detect
from lapse.hb import HappensBefore
from lapse.model import Event, Op, ResourceAccess, Trace


def _ev(eid, turn=None, branch=None, parent_id="root"):
    return Event(id=eid, tool_name="t", parent_id=parent_id, turn=turn, branch=branch)


def test_same_branch_different_turns_are_ordered():
    hb = HappensBefore(Trace(events=[_ev("a", turn=0, branch="m"), _ev("b", turn=1, branch="m")]))
    assert hb.concurrent("a", "b") is False   # sequential within one branch


def test_different_branches_are_concurrent_even_across_turns():
    hb = HappensBefore(Trace(events=[_ev("a", turn=1, branch="b1"), _ev("b", turn=2, branch="b2")]))
    assert hb.concurrent("a", "b") is True     # parallel fan-out branches


def test_branch_none_preserves_turn_ordering():
    # no branch info -> today's behavior: different turns are ordered
    hb = HappensBefore(Trace(events=[_ev("a", turn=0), _ev("b", turn=1)]))
    assert hb.concurrent("a", "b") is False


def test_same_branch_same_turn_still_concurrent():
    hb = HappensBefore(Trace(events=[_ev("a", turn=0, branch="m"), _ev("b", turn=0, branch="m")]))
    assert hb.concurrent("a", "b") is True


def _w(eid, turn, branch, resource="db://acct/1"):
    return Event(id=eid, tool_name="charge", parent_id="root", turn=turn, branch=branch,
                 accesses=(ResourceAccess(resource, Op.WRITE, "test"),))


def test_detect_flags_cross_branch_fanout_race():
    # two parallel branches write the same resource in different turns -> RACE (previously missed)
    races = detect(Trace(events=[_w("a", 1, "b1"), _w("b", 2, "b2")]))
    assert len(races) == 1


def test_detect_ignores_sequential_same_branch_writes():
    races = detect(Trace(events=[_w("a", 0, "m"), _w("b", 1, "m")]))
    assert races == []
