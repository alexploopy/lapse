from __future__ import annotations

from lapse.detect import detect
from lapse.model import Anomaly, Event, Op, ResourceAccess, Severity, Trace


def _wev(eid, tool, rid, provenance):
    return Event(id=eid, tool_name=tool,
                 accesses=(ResourceAccess(rid, Op.WRITE, provenance),))


def _ww(races):
    return [r for r in races if r.anomaly is Anomaly.WRITE_WRITE]


def test_two_inferred_default_writes_are_medium():
    t = Trace(events=[_wev("a", "frobnicate", "tool://frobnicate/1", "default"),
                      _wev("b", "frobnicate", "tool://frobnicate/1", "default")])
    races = _ww(detect(t))
    assert races and all(r.severity is Severity.MEDIUM for r in races)


def test_money_named_tool_write_write_is_high_even_on_heuristic():
    t = Trace(events=[_wev("a", "charge_card", "tool://charge_card/c1", "heuristic"),
                      _wev("b", "charge_card", "tool://charge_card/c1", "heuristic")])
    races = _ww(detect(t))
    assert races and races[0].severity is Severity.HIGH


def test_declared_write_write_is_high():
    t = Trace(events=[_wev("a", "x", "db://o/1", "declared"),
                      _wev("b", "x", "db://o/1", "declared")])
    races = _ww(detect(t))
    assert races and races[0].severity is Severity.HIGH


def test_lost_update_is_high_regardless_of_provenance():
    def _rmw(eid):
        return Event(id=eid, tool_name="bump", accesses=(
            ResourceAccess("tool://bump/1", Op.READ, "default"),
            ResourceAccess("tool://bump/1", Op.WRITE, "default"),
        ))
    races = detect(Trace(events=[_rmw("a"), _rmw("b")]))
    lu = [r for r in races if r.anomaly is Anomaly.LOST_UPDATE]
    assert lu and lu[0].severity is Severity.HIGH
