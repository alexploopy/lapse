from __future__ import annotations

import pytest
from lapse.model import Event, Trace, Op, ResourceAccess, Race, Anomaly
from lapse.report import render_race, render_report


def _ev(id, tool, args, accesses, spawn_site=None):
    return Event(
        id=id,
        tool_name=tool,
        args=args,
        spawn_site=spawn_site,
        accesses=tuple(ResourceAccess(r, op, "test") for r, op in accesses),
    )


def _trace():
    a = _ev("a", "charge_card", {"cust": "c42"}, [("stripe://charges/c42", Op.WRITE)], "Send(pay) b1")
    b = _ev("b", "charge_card", {"cust": "c42"}, [("stripe://charges/c42", Op.WRITE)], "Send(pay) b2")
    return Trace(events=[a, b]), a, b


def test_render_race_contains_key_fields():
    trace, a, b = _trace()
    race = Race(Anomaly.WRITE_WRITE, "stripe://charges/c42", "a", "b")
    out = render_race(race, trace)
    assert "RACE DETECTED: write-write" in out
    assert "stripe://charges/c42" in out
    assert "charge_card" in out
    assert "Confidence: OBSERVED" in out
    assert "id=a" in out  # location upgrade from spawned_at
    assert "Severity:" in out
    assert "[A]" in out
    assert "WRITE" in out


def test_render_report_empty():
    trace, _, _ = _trace()
    assert render_report([], trace) == "No races detected."


def test_render_report_joins_multiple():
    trace, _, _ = _trace()
    races = [
        Race(Anomaly.WRITE_WRITE, "stripe://charges/c42", "a", "b"),
        Race(Anomaly.WRITE_WRITE, "stripe://charges/c42", "a", "b"),
    ]
    out = render_report(races, trace)
    assert out.count("RACE DETECTED") == 2


def test_render_race_missing_event_raises():
    trace, _, _ = _trace()
    race = Race(Anomaly.WRITE_WRITE, "stripe://charges/c42", "a", "ghost")
    with pytest.raises(KeyError):
        render_race(race, trace)


def test_render_write_skew_has_narration():
    from lapse.model import Event, Trace, Op, ResourceAccess, Race, Anomaly
    from lapse.report import render_race
    a = Event(id="a", tool_name="t", accesses=(ResourceAccess("db://oncall/alice", Op.WRITE, "test"),))
    b = Event(id="b", tool_name="t", accesses=(ResourceAccess("db://oncall/bob", Op.WRITE, "test"),))
    out = render_race(Race(Anomaly.WRITE_SKEW, "db://oncall/alice", "a", "b"), Trace(events=[a, b]))
    assert "RACE DETECTED: write skew" in out
    assert "serial order" in out  # the why-narration mentions non-serializability
