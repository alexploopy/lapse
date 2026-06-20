from __future__ import annotations

from lapse.model import Anomaly, Confidence, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.report import render_race


def _ev(eid, prov):
    return Event(id=eid, tool_name="deposit", args={"account": 1}, parent_id="turn", turn=0,
                 accesses=(ResourceAccess("tool://deposit/1", Op.WRITE, prov),))


def test_heuristic_resource_shows_provenance_and_caveat():
    race = Race(Anomaly.WRITE_WRITE, "tool://deposit/1", "a", "b", Confidence.OBSERVED, Severity.HIGH)
    out = render_race(race, Trace(events=[_ev("a", "heuristic"), _ev("b", "heuristic")]))
    assert "heuristic" in out
    assert "@reads" in out or "inferred" in out


def test_declared_resource_no_caveat():
    race = Race(Anomaly.WRITE_WRITE, "tool://deposit/1", "a", "b", Confidence.OBSERVED, Severity.HIGH)
    out = render_race(race, Trace(events=[_ev("a", "declared"), _ev("b", "declared")]))
    assert "inferred" not in out
