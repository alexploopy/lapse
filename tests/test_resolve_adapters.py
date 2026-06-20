from __future__ import annotations

import pytest

from lapse.model import Event, Op
from lapse.decorators import clear_footprints, writes
from lapse.resolve import resolve


@pytest.fixture(autouse=True)
def _clean():
    clear_footprints()
    yield
    clear_footprints()


def test_resolve_uses_http_adapter():
    (a,) = resolve(Event(id="e", tool_name="call_api", args={"method": "POST", "path": "/charges/c1"}))
    assert a.op is Op.WRITE
    assert a.resource_id == "http:/charges/c1"
    assert a.provenance == "http"


def test_resolve_uses_sql_adapter():
    (a,) = resolve(Event(id="e", tool_name="run", args={"sql": "SELECT 1 FROM orders"}))
    assert a.resource_id == "sql:orders"
    assert a.provenance == "sql"


def test_declared_footprint_still_wins_over_adapter():
    @writes("db://orders/{id}")
    def call_api(id, method, path):
        return id

    (a,) = resolve(Event(id="e", tool_name="call_api",
                         args={"id": 7, "method": "GET", "path": "/x"}))
    assert a.provenance == "declared"
    assert a.resource_id == "db://orders/7"


def test_non_matching_event_still_uses_heuristic():
    (a,) = resolve(Event(id="e", tool_name="charge_card", args={"customer_id": "c1"}))
    assert a.provenance == "heuristic"
    assert a.resource_id == "tool://charge_card/c1"
