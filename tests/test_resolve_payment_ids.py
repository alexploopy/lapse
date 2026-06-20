from __future__ import annotations

from lapse.model import Event
from lapse.resolve import _heuristic_resource_id


def _ev(tool, **args):
    return Event(id="e", tool_name=tool, args=args)


def test_payment_intent_is_recognized_as_identifier():
    rid = _heuristic_resource_id(_ev("confirm_payment", payment_intent="pi_99"))
    assert rid == "tool://confirm_payment/pi_99"


def test_charge_id_and_invoice_id_recognized():
    assert _heuristic_resource_id(_ev("settle", charge_id="ch_1")) == "tool://settle/ch_1"
    assert _heuristic_resource_id(_ev("finalize", invoice_id="in_7")) == "tool://finalize/in_7"


def test_customer_id_still_outranks_charge_id_so_double_charge_collides():
    # two charges to the SAME customer must collide (same resource id) even when a
    # per-charge id is also present — customer_id is the collision key, not charge_id.
    a = _heuristic_resource_id(_ev("create_charge", customer_id="cus_1", charge_id="ch_a"))
    b = _heuristic_resource_id(_ev("create_charge", customer_id="cus_1", charge_id="ch_b"))
    assert a == b == "tool://create_charge/cus_1"
