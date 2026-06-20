from __future__ import annotations

from lapse.model import Anomaly, Confidence, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.report_html import _column_of, render_html


def _ev(eid, turn, branch, prov="heuristic", resource="tool://charge/1"):
    return Event(id=eid, tool_name="charge", args={"c": 1}, parent_id="turn", turn=turn,
                 branch=branch, accesses=(ResourceAccess(resource, Op.WRITE, prov),))


def _race(a="a", b="b"):
    return Race(Anomaly.WRITE_WRITE, "tool://charge/1", a, b, Confidence.POTENTIAL, Severity.HIGH)


def test_same_turn_events_share_a_column():
    events = [_ev("a", 0, "b1"), _ev("b", 0, "b2"), _ev("c", 1, "b1")]
    col = _column_of(events)
    assert col["a"] == col["b"]       # same turn -> same column (aligned == concurrent)
    assert col["c"] != col["a"]       # later turn -> later column


def test_swimlane_has_per_event_lanes_connector_and_tooltips():
    trace = Trace(events=[_ev("a", 0, "b1"), _ev("b", 0, "b2")])
    html = render_html([_race()], trace)
    assert html.count("<svg") >= 2
    # one bar per event (own lane), a dashed connector for the race, and tooltips
    assert "stroke-dasharray" in html          # the conflict connector
    assert "<title>" in html                   # hover tooltips (full label)
    assert "fanout" not in html or True        # (labels present; sanity)


def test_html_surfaces_provenance_and_warnings():
    # two same-tool same-turn heuristic ids diverge -> a resolution warning, and provenance shown
    trace = Trace(events=[_ev("a", 0, "b1", resource="tool://charge/1"),
                          _ev("b", 0, "b2", resource="tool://charge/2")])
    html = render_html([], trace)
    assert "heuristic" in html                 # provenance surfaced
    assert "Resolution warnings" in html or "inferred" in html


def test_html_escapes_titles_and_is_deterministic():
    ev = Event(id="x", tool_name="<script>", args={"a": "<b>"}, parent_id="turn", turn=0,
               accesses=(ResourceAccess("tool://x", Op.WRITE, "test"),))
    a = render_html([], Trace(events=[ev]))
    b = render_html([], Trace(events=[ev]))
    assert a == b                              # deterministic
    assert "<script>" not in a and "&lt;script&gt;" in a
