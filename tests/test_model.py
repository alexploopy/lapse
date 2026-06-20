from __future__ import annotations

from lapse.model import (
    Op,
    Anomaly,
    Confidence,
    Severity,
    ResourceAccess,
    Event,
    Trace,
    Race,
    trace_to_json,
    trace_from_json,
)


def test_event_defaults():
    e = Event(id="e1", tool_name="charge_card")
    assert e.args == {}
    assert e.accesses == ()
    assert e.parent_id is None


def test_trace_by_id():
    a = Event(id="a", tool_name="t")
    b = Event(id="b", tool_name="t")
    trace = Trace(events=[a, b])
    assert trace.by_id() == {"a": a, "b": b}


def test_trace_json_round_trip():
    e = Event(
        id="e1",
        tool_name="charge_card",
        args={"amount": 10, "cust": "c42"},
        parent_id="turn1",
        idempotency_key=None,
        accesses=(ResourceAccess("db://charges/c42", Op.WRITE, "declared"),),
    )
    trace = Trace(events=[e])
    restored = trace_from_json(trace_to_json(trace))
    assert restored.events[0].id == "e1"
    assert restored.events[0].args == {"amount": 10, "cust": "c42"}
    assert restored.events[0].accesses[0].op is Op.WRITE
    assert restored.events[0].accesses[0].resource_id == "db://charges/c42"


def test_race_to_dict():
    r = Race(Anomaly.WRITE_WRITE, "db://orders/1", "a", "b")
    d = r.to_dict()
    assert d["anomaly"] == "write-write"
    assert d["confidence"] == "OBSERVED"
    assert d["severity"] == "HIGH"
    assert (d["event_a_id"], d["event_b_id"]) == ("a", "b")


def test_write_skew_anomaly_value():
    from lapse.model import Anomaly
    assert Anomaly.WRITE_SKEW.value == "write skew"
