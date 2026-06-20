from __future__ import annotations

import lapse
from lapse.model import Anomaly, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.sarif import _SARIF_VERSION, to_sarif


def _trace():
    a = Event(id="a", tool_name="t", accesses=(ResourceAccess("r", Op.WRITE, "test"),))
    b = Event(id="b", tool_name="t", accesses=(ResourceAccess("r", Op.WRITE, "test"),))
    return Trace(events=[a, b])


def test_version_constant_and_schema_agree():
    assert _SARIF_VERSION == "2.1.0"
    log = to_sarif([], _trace())
    assert log["version"] == _SARIF_VERSION
    assert _SARIF_VERSION in log["$schema"]


def test_level_maps_from_severity():
    tr = _trace()
    high = Race(Anomaly.WRITE_WRITE, "r", "a", "b", severity=Severity.HIGH)
    med = Race(Anomaly.WRITE_WRITE, "r", "a", "b", severity=Severity.MEDIUM)
    low = Race(Anomaly.WRITE_WRITE, "r", "a", "b", severity=Severity.LOW)
    levels = [to_sarif([r], tr)["runs"][0]["results"][0]["level"] for r in (high, med, low)]
    assert levels == ["error", "warning", "note"]


def test_driver_reports_package_version():
    log = to_sarif([], _trace())
    assert log["runs"][0]["tool"]["driver"]["version"] == lapse.__version__
