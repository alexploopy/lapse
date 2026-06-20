from __future__ import annotations

import json

from lapse.model import Event, Trace, Op, ResourceAccess, Race, Anomaly
from lapse.sarif import to_sarif


def _trace():
    a = Event(id="a", tool_name="charge_card", accesses=(ResourceAccess("stripe:/c1", Op.WRITE, "test"),))
    b = Event(id="b", tool_name="charge_card", accesses=(ResourceAccess("stripe:/c1", Op.WRITE, "test"),))
    return Trace(events=[a, b])


def test_sarif_shape_and_result():
    trace = _trace()
    races = [Race(Anomaly.WRITE_WRITE, "stripe:/c1", "a", "b")]
    log = to_sarif(races, trace)
    assert log["version"] == "2.1.0"
    assert "$schema" in log
    run = log["runs"][0]
    assert run["tool"]["driver"]["name"] == "lapse"
    assert any(rule["id"] == "write-write" for rule in run["tool"]["driver"]["rules"])
    res = run["results"][0]
    assert res["ruleId"] == "write-write"
    assert res["level"] == "error"
    assert "stripe:/c1" in res["message"]["text"]
    assert res["properties"]["resource_id"] == "stripe:/c1"
    # round-trips as JSON
    assert json.loads(json.dumps(log)) == log


def test_sarif_empty_is_valid():
    log = to_sarif([], _trace())
    assert log["version"] == "2.1.0"
    assert log["runs"][0]["results"] == []
    assert log["runs"][0]["tool"]["driver"]["rules"] == []


def test_sarif_result_has_location_and_fingerprint():
    a = Event(id="a", tool_name="t", accesses=(ResourceAccess("stripe:/c1", Op.WRITE, "test"),))
    b = Event(id="b", tool_name="t", accesses=(ResourceAccess("stripe:/c1", Op.WRITE, "test"),))
    log = to_sarif([Race(Anomaly.WRITE_WRITE, "stripe:/c1", "a", "b")], Trace(events=[a, b]))
    res = log["runs"][0]["results"][0]
    assert res["locations"][0]["logicalLocations"][0]["fullyQualifiedName"] == "stripe:/c1"
    assert "lapseRace/v1" in res["partialFingerprints"]
