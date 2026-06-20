from __future__ import annotations

from lapse.capture.langgraph import LapseCallbackHandler
from lapse.detect import detect
from lapse.model import Anomaly, Severity
from lapse.resolve import resolve_trace


def _start(h, rid, parent, name, args, **kw):
    h.on_tool_start({"name": name}, "", run_id=rid, parent_run_id=parent, inputs=args, **kw)


def test_concurrent_charges_same_customer_flagged_without_annotation():
    # one turn fans out two charges to the same customer on two branches (Send-style)
    h = LapseCallbackHandler()
    _start(h, "c1", "t", "create_charge", {"customer_id": "cus_42", "amount": 50},
           metadata={"langgraph_node": "a"})
    _start(h, "c2", "t", "create_charge", {"customer_id": "cus_42", "amount": 50},
           metadata={"langgraph_node": "b"})
    trace = h.build_trace()
    resolve_trace(trace)
    races = detect(trace)
    hit = [r for r in races if r.resource_id == "tool://create_charge/cus_42"]
    assert hit, races
    assert hit[0].anomaly is Anomaly.WRITE_WRITE
    assert hit[0].severity is Severity.HIGH   # money-moving tool name -> HIGH


def test_transfer_fanout_collision_on_destination_flagged():
    h = LapseCallbackHandler()
    _start(h, "x1", "t", "transfer", {"from_account": 1, "to_account": 9},
           metadata={"langgraph_node": "a"})
    _start(h, "x2", "t", "transfer", {"from_account": 2, "to_account": 9},
           metadata={"langgraph_node": "b"})
    trace = h.build_trace()
    resolve_trace(trace)
    races = detect(trace)
    assert any(r.resource_id == "tool://transfer/9" for r in races), races


def test_success_then_retry_charge_is_non_idempotent_retry_without_annotation():
    h = LapseCallbackHandler()
    _start(h, "o", "t1", "create_charge", {"customer_id": "cus_42", "amount": 50})
    h.on_tool_end("ok", run_id="o")            # committed on the server
    _start(h, "r", "t2", "create_charge", {"customer_id": "cus_42", "amount": 50},
           tags=["retry"])                      # framework re-fires, marked as a retry
    h.on_tool_end("ok", run_id="r")
    trace = h.build_trace()
    resolve_trace(trace)
    races = detect(trace)
    assert any(x.anomaly is Anomaly.NON_IDEMPOTENT_RETRY for x in races), races
