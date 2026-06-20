from __future__ import annotations

from lapse.model import Event, Trace, Anomaly
from lapse.resolve import resolve_trace
from lapse.detect import detect


def _charge(eid, customer_id):
    return Event(
        id=eid,
        tool_name="charge_card",
        args={"customer_id": customer_id},
        parent_id="turn",
    )


def test_identical_args_collide_to_one_race():
    # Two concurrent charge_card calls on the same customer must resolve to the
    # SAME resource id and be flagged as exactly one race. This is the
    # load-bearing "identical resources -> identical strings" contract, exercised
    # through the real resolver (not hand-built accesses).
    trace = Trace(events=[_charge("a", "c42"), _charge("b", "c42")])
    resolve_trace(trace)
    assert trace.events[0].accesses[0].resource_id == trace.events[1].accesses[0].resource_id
    races = detect(trace)
    assert len(races) == 1
    assert races[0].anomaly is Anomaly.WRITE_WRITE
    assert races[0].resource_id == "tool://charge_card/c42"


def test_distinct_args_do_not_collide():
    trace = Trace(events=[_charge("a", "c1"), _charge("b", "c2")])
    resolve_trace(trace)
    assert detect(trace) == []
