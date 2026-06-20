from __future__ import annotations

import pytest

from lapse.model import Event, Trace
from lapse.pytest_plugin import assert_no_races


def _two_charges(cust="c1"):
    return Trace(events=[
        Event(id="a", tool_name="charge_card", args={"customer_id": cust}, parent_id="turn"),
        Event(id="b", tool_name="charge_card", args={"customer_id": cust}, parent_id="turn"),
    ])


def test_assert_no_races_raises_on_racy_trace():
    with pytest.raises(AssertionError) as ei:
        assert_no_races(_two_charges())
    assert "RACE DETECTED" in str(ei.value)


def test_assert_no_races_passes_on_clean_trace():
    clean = Trace(events=[
        Event(id="a", tool_name="get_balance", args={"customer_id": "c1"}, parent_id="turn"),
    ])
    assert_no_races(clean)  # no raise


def test_allow_whitelists_known_race():
    racy = _two_charges()
    # without allow it raises; whitelisting the resource makes it pass
    import pytest as _pytest
    with _pytest.raises(AssertionError):
        assert_no_races(_two_charges())
    assert_no_races(racy, allow={"tool://charge_card/c1"})  # no raise


def test_allow_by_anomaly_value():
    assert_no_races(_two_charges(), allow={"write-write"})  # no raise
