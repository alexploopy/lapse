from __future__ import annotations

from lapse.capture.langgraph import LapseCallbackHandler
from lapse.detect import detect
from lapse.model import Op, ResourceAccess


def _start(h, run_id, parent, name, args, metadata=None):
    h.on_tool_start({"name": name}, "", run_id=run_id, parent_run_id=parent,
                    inputs=args, metadata=metadata)


def test_branch_taken_from_checkpoint_ns():
    h = LapseCallbackHandler()
    _start(h, "a", "p1", "charge", {"x": 1}, metadata={"checkpoint_ns": "fanout:0"})
    _start(h, "b", "p2", "charge", {"x": 1}, metadata={"checkpoint_ns": "fanout:1"})
    branches = {e.id: e.branch for e in h.build_trace().events}
    assert branches == {"a": "fanout:0", "b": "fanout:1"}


def test_branch_falls_back_to_langgraph_node_then_none():
    h = LapseCallbackHandler()
    _start(h, "a", "p1", "charge", {"x": 1}, metadata={"langgraph_node": "tools"})
    _start(h, "b", "p2", "charge", {"x": 1}, metadata=None)
    bm = {e.id: e.branch for e in h.build_trace().events}
    assert bm["a"] == "tools" and bm["b"] is None


def test_distinct_branch_batches_are_flagged_as_concurrent():
    # two fan-out branches (distinct checkpoint_ns), distinct ToolNode parents/turns,
    # writing the same resource -> a race that the old per-turn gate would have missed.
    h = LapseCallbackHandler()
    _start(h, "a", "p1", "charge", {"acct": 1}, metadata={"checkpoint_ns": "b0"})
    _start(h, "b", "p2", "charge", {"acct": 1}, metadata={"checkpoint_ns": "b1"})
    trace = h.build_trace()
    for e in trace.events:
        e.accesses = (ResourceAccess("tool://charge/1", Op.WRITE, "test"),)
    assert len(detect(trace)) == 1
