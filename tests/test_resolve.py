from __future__ import annotations

import pytest

from lapse.model import Event, Op, Trace
from lapse.decorators import writes, reads, clear_footprints
from lapse.resolve import resolve, extract_idempotency_key, resolve_trace


@pytest.fixture(autouse=True)
def _clean():
    clear_footprints()
    yield
    clear_footprints()


def test_declared_footprint_fills_template():
    @writes("db://orders/{id}")
    def update_order(id):
        return id

    e = Event(id="e1", tool_name="update_order", args={"id": 4172})
    (access,) = resolve(e)
    assert access.resource_id == "db://orders/4172"
    assert access.op is Op.WRITE
    assert access.provenance == "declared"


def test_heuristic_read_for_get_prefix():
    e = Event(id="e1", tool_name="get_balance", args={"id": "c42"})
    (access,) = resolve(e)
    assert access.op is Op.READ
    assert access.provenance == "heuristic"
    assert access.resource_id == "tool://get_balance/c42"


def test_heuristic_write_for_charge():
    e = Event(id="e1", tool_name="charge_card", args={"customer_id": "c42"})
    (access,) = resolve(e)
    assert access.op is Op.WRITE
    assert access.provenance == "heuristic"


def test_unknown_tool_defaults_to_writer():
    e = Event(id="e1", tool_name="frobnicate", args={})
    (access,) = resolve(e)
    assert access.op is Op.WRITE
    assert access.provenance == "default"
    assert access.resource_id == "tool://frobnicate"


def test_idempotency_key_extraction():
    assert extract_idempotency_key({"idempotency_key": "abc"}) == "abc"
    assert extract_idempotency_key({"client_token": "xyz"}) == "xyz"
    assert extract_idempotency_key({"amount": 10}) is None


def test_idempotency_key_excluded_from_resource_id():
    a = Event(id="a", tool_name="charge", args={"customer_id": "c1", "idempotency_key": "k1"})
    b = Event(id="b", tool_name="charge", args={"customer_id": "c1", "idempotency_key": "k2"})
    (acc_a,) = resolve(a)
    (acc_b,) = resolve(b)
    assert acc_a.resource_id == acc_b.resource_id  # same resource despite different keys


def test_resolve_trace_fills_in_place():
    e = Event(id="e1", tool_name="charge_card", args={"customer_id": "c42", "idempotency_key": "k"})
    trace = Trace(events=[e])
    resolve_trace(trace)
    assert trace.events[0].accesses  # populated
    assert trace.events[0].idempotency_key == "k"


def test_resolve_trace_preserves_existing_accesses():
    from lapse.model import ResourceAccess

    e = Event(
        id="e1",
        tool_name="charge_card",
        args={"customer_id": "c42"},
        accesses=(ResourceAccess("db://custom/1", Op.READ, "manual"),),
    )
    resolve_trace(Trace(events=[e]))
    assert e.accesses == (ResourceAccess("db://custom/1", Op.READ, "manual"),)


def test_resolve_trace_preserves_existing_idempotency_key():
    e = Event(
        id="e1",
        tool_name="charge_card",
        args={"idempotency_key": "k"},
        idempotency_key="existing",
    )
    resolve_trace(Trace(events=[e]))
    assert e.idempotency_key == "existing"
