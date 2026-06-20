# tests/provoke/test_from_trace.py
from __future__ import annotations

from lapse.model import Anomaly, Confidence, Event, Op, ResourceAccess, Trace
from lapse.provoke import provoke_from_trace


def _rmw(id, turn, resource="db://acct/1", parent="turn"):
    return Event(id=id, tool_name="deposit", parent_id=parent, turn=turn,
                 accesses=(ResourceAccess(resource, Op.READ, "test"),
                           ResourceAccess(resource, Op.WRITE, "test")))


def test_concurrent_rmw_trace_is_provoked_with_real_events():
    trace = Trace(events=[_rmw("a", 0), _rmw("b", 0)])
    result = provoke_from_trace(trace, seeds=range(50))
    mv = result.minimal_violation
    assert mv is not None, "a concurrent read-modify-write pair must be provokable"
    race = mv.races[0]
    assert race.anomaly is Anomaly.LOST_UPDATE
    assert race.confidence is Confidence.PROVOKED
    assert race.resource_id == "db://acct/1"
    assert {race.event_a_id, race.event_b_id} == {"a", "b"}
    assert 0.0 < result.detection_probability <= 1.0


def test_cross_turn_rmw_is_not_provoked():
    # different turns -> causally ordered -> not a concurrent conflict group
    trace = Trace(events=[_rmw("a", 0), _rmw("b", 1)])
    assert provoke_from_trace(trace).minimal_violation is None


def test_single_event_is_not_provoked():
    assert provoke_from_trace(Trace(events=[_rmw("a", 0)])).minimal_violation is None
