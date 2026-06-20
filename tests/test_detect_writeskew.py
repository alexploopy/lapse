from __future__ import annotations

from lapse.model import Event, Trace, Op, ResourceAccess, Anomaly
from lapse.detect import detect


def _ev(id, agent, accesses):
    return Event(id=id, tool_name="t", agent_id=agent, parent_id="root",
                 accesses=tuple(ResourceAccess(r, op, "test") for r, op in accesses))


def test_detect_includes_write_skew():
    trace = Trace(events=[
        _ev("a_ry", "A", [("oncall/bob", Op.READ)]),
        _ev("a_w", "A", [("oncall/alice", Op.WRITE)]),
        _ev("b_rx", "B", [("oncall/alice", Op.READ)]),
        _ev("b_w", "B", [("oncall/bob", Op.WRITE)]),
    ])
    anomalies = {r.anomaly for r in detect(trace)}
    assert Anomaly.WRITE_SKEW in anomalies


def test_lost_update_not_also_flagged_as_write_skew():
    # two concurrent RMW on the SAME resource: lost-update, never write-skew
    trace = Trace(events=[
        _ev("a", "A", [("x", Op.READ), ("x", Op.WRITE)]),
        _ev("b", "B", [("x", Op.READ), ("x", Op.WRITE)]),
    ])
    anomalies = {r.anomaly for r in detect(trace)}
    assert Anomaly.WRITE_SKEW not in anomalies
    assert Anomaly.LOST_UPDATE in anomalies
