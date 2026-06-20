from __future__ import annotations

from lapse.model import Anomaly, Confidence, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.report import remedy_for, render_race


def _ev(id):
    return Event(id=id, tool_name="deposit", args={"account": 1},
                 parent_id="turn",
                 accesses=(ResourceAccess("tool://deposit/1", Op.WRITE, "test"),))


def test_remedy_for_each_anomaly_is_nonempty():
    for a in Anomaly:
        assert remedy_for(a).strip()


def test_render_race_includes_remedy_and_repro():
    race = Race(Anomaly.WRITE_WRITE, "tool://deposit/1", "a", "b", Confidence.OBSERVED, Severity.HIGH)
    out = render_race(race, Trace(events=[_ev("a"), _ev("b")]))
    assert "Suggested fix:" in out
    assert "Minimal repro:" in out
    assert "deposit" in out
