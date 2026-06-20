from __future__ import annotations

from lapse.capture.langgraph import LapseCallbackHandler


def test_handler_builds_events_from_tool_callbacks():
    h = LapseCallbackHandler()
    h.on_tool_start(
        {"name": "charge_card"},
        "",
        run_id="run-a",
        parent_run_id="turn-1",
        inputs={"customer_id": "c42", "amount": 10},
    )
    h.on_tool_end("charged", run_id="run-a")
    h.on_tool_start(
        {"name": "charge_card"},
        "",
        run_id="run-b",
        parent_run_id="turn-1",
        inputs={"customer_id": "c42", "amount": 10},
    )
    h.on_tool_end("charged", run_id="run-b")

    trace = h.build_trace()
    assert [e.id for e in trace.events] == ["run-a", "run-b"]
    a = trace.events[0]
    assert a.tool_name == "charge_card"
    assert a.args == {"customer_id": "c42", "amount": 10}
    assert a.parent_id == "turn-1"
    assert a.result == "charged"


def test_handler_records_tool_error():
    h = LapseCallbackHandler()
    h.on_tool_start({"name": "charge_card"}, "", run_id="run-a", parent_run_id="turn-1", inputs={})
    h.on_tool_error(RuntimeError("timeout"), run_id="run-a")
    trace = h.build_trace()
    assert trace.events[0].error == "timeout"
