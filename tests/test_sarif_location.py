from __future__ import annotations

from lapse.model import Anomaly, Confidence, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.sarif import to_sarif


def _trace():
    e = lambda i: Event(id=i, tool_name="t", accesses=(ResourceAccess("tool://x/1", Op.WRITE, "heuristic"),))
    return Trace(events=[e("a"), e("b")])


def test_result_has_physical_and_logical_location():
    race = Race(Anomaly.WRITE_WRITE, "tool://x/1", "a", "b", Confidence.OBSERVED, Severity.HIGH)
    log = to_sarif([race], _trace(), trace_uri="traces/t.json")
    loc = log["runs"][0]["results"][0]["locations"][0]
    assert loc["physicalLocation"]["artifactLocation"]["uri"] == "traces/t.json"
    assert loc["logicalLocations"][0]["fullyQualifiedName"] == "tool://x/1"


def test_trace_uri_defaults_gracefully():
    race = Race(Anomaly.WRITE_WRITE, "tool://x/1", "a", "b")
    log = to_sarif([race], _trace())   # no uri -> a stable default, still valid
    loc = log["runs"][0]["results"][0]["locations"][0]
    assert "physicalLocation" in loc
