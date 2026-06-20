from __future__ import annotations

from lapse.model import Event, Trace, Op, ResourceAccess, Race, Anomaly
from lapse.report_html import render_html


def _trace():
    a = Event(id="a", tool_name="charge_card", args={"cust": "<c1>"},
              accesses=(ResourceAccess("stripe:/c1", Op.WRITE, "test"),))
    b = Event(id="b", tool_name="charge_card", args={"cust": "c1"},
              accesses=(ResourceAccess("stripe:/c1", Op.WRITE, "test"),))
    return Trace(events=[a, b])


def test_html_contains_race_and_is_document():
    html = render_html([Race(Anomaly.WRITE_WRITE, "stripe:/c1", "a", "b")], _trace())
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert "<style>" in html
    assert "write-write" in html
    assert "stripe:/c1" in html
    assert "charge_card" in html


def test_html_escapes_dynamic_text():
    html = render_html([Race(Anomaly.WRITE_WRITE, "stripe:/c1", "a", "b")], _trace())
    # the literal "<c1>" arg must be escaped, never emitted raw
    assert "<c1>" not in html
    assert "&lt;c1&gt;" in html


def test_html_empty():
    html = render_html([], _trace())
    assert "No races detected" in html
    assert html.lstrip().lower().startswith("<!doctype html>")


# ---- new tests for swimlane + conflict graph ----
from lapse.model import Anomaly, Confidence, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.report_html import render_html


def _ev(eid, turn, resource="tool://deposit/1"):
    return Event(id=eid, tool_name="deposit", args={"account": 1}, parent_id="turn", turn=turn,
                 accesses=(ResourceAccess(resource, Op.WRITE, "test"),))


def test_html_has_swimlane_and_conflict_svg():
    trace = Trace(events=[_ev("a", 0), _ev("b", 0)])
    race = Race(Anomaly.WRITE_WRITE, "tool://deposit/1", "a", "b",
                Confidence.OBSERVED, Severity.HIGH)
    html = render_html([race], trace)
    assert "<!doctype html>" in html
    assert "<svg" in html                      # inline SVG present
    assert html.count("<svg") >= 2             # swimlane + conflict graph
    assert "swimlane" in html.lower() and "conflict" in html.lower()
    # the raced anomaly is named in the conflict view
    assert "write-write" in html


def test_html_timeline_renders_without_races():
    trace = Trace(events=[_ev("a", 0), _ev("b", 1)])
    html = render_html([], trace)
    assert "<!doctype html>" in html
    assert "<svg" in html                      # timeline still drawn
    assert "No races detected" in html


def test_html_escapes_event_fields():
    ev = Event(id="x", tool_name="<script>", args={"a": "<b>"}, parent_id="turn", turn=0,
               accesses=(ResourceAccess("tool://x", Op.WRITE, "test"),))
    html = render_html([], Trace(events=[ev]))
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
