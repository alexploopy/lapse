from __future__ import annotations

from lapse.decorators import clear_footprints, commutative, commutative_for, footprints_for, reads, writes
from lapse.detect import detect
from lapse.model import Event, Op, ResourceAccess, Trace
from lapse.resolve import resolve


def _acc(rid, op, commutative=False):
    return ResourceAccess(rid, op, "test", commutative=commutative)


def _ev(eid, accesses, turn=0):
    return Event(id=eid, tool_name="t", parent_id="turn", turn=turn, accesses=tuple(accesses))


def test_both_commutative_writes_are_suppressed():
    a = _ev("a", [_acc("db://log", Op.WRITE, commutative=True)])
    b = _ev("b", [_acc("db://log", Op.WRITE, commutative=True)])
    assert detect(Trace(events=[a, b])) == []


def test_non_commutative_writes_still_race():
    a = _ev("a", [_acc("db://x", Op.WRITE)])
    b = _ev("b", [_acc("db://x", Op.WRITE)])
    assert len(detect(Trace(events=[a, b]))) == 1


def test_only_one_side_commutative_still_races():
    a = _ev("a", [_acc("db://x", Op.WRITE, commutative=True)])
    b = _ev("b", [_acc("db://x", Op.WRITE, commutative=False)])
    assert len(detect(Trace(events=[a, b]))) == 1


def test_commutative_decorator_registers_and_resolve_marks_it():
    clear_footprints()
    try:
        @writes("tool://append/{log}")
        @commutative("tool://append/{log}")
        def append(log):  # noqa: ANN001
            ...
        assert commutative_for("append") == ["tool://append/{log}"]
        accesses = resolve(Event(id="e", tool_name="append", args={"log": "L1"}))
        assert any(a.resource_id == "tool://append/L1" and a.commutative for a in accesses)
    finally:
        clear_footprints()
