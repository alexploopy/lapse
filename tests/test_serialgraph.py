from __future__ import annotations

from lapse.model import Event, Trace, Op, ResourceAccess, Anomaly
from lapse.serialgraph import transactions_of, detect_write_skew


def _ev(id, agent, accesses, parent_id="root"):
    return Event(
        id=id, tool_name="t", agent_id=agent, parent_id=parent_id,
        accesses=tuple(ResourceAccess(r, op, "test") for r, op in accesses),
    )


def test_transactions_grouped_by_agent():
    trace = Trace(events=[
        _ev("a1", "A", [("x", Op.READ)]),
        _ev("a2", "A", [("x", Op.WRITE)]),
        _ev("b1", "B", [("y", Op.READ)]),
    ])
    txns = {t.agent_id: t for t in transactions_of(trace)}
    assert txns["A"].reads == {"x"} and txns["A"].writes == {"x"}
    assert txns["B"].reads == {"y"} and txns["B"].writes == set()


def test_classic_write_skew_is_flagged():
    # A reads {x,y}, writes x ; B reads {x,y}, writes y. Disjoint writes,
    # mutual rw anti-deps, concurrent (both under root) => write skew.
    trace = Trace(events=[
        _ev("a_rx", "A", [("oncall/alice", Op.READ)]),
        _ev("a_ry", "A", [("oncall/bob", Op.READ)]),
        _ev("a_w", "A", [("oncall/alice", Op.WRITE)]),
        _ev("b_rx", "B", [("oncall/alice", Op.READ)]),
        _ev("b_ry", "B", [("oncall/bob", Op.READ)]),
        _ev("b_w", "B", [("oncall/bob", Op.WRITE)]),
    ])
    races = detect_write_skew(trace)
    assert len(races) == 1
    assert races[0].anomaly is Anomaly.WRITE_SKEW


def test_same_resource_write_is_not_write_skew():
    # both write the SAME resource => that's lost-update/write-write territory,
    # NOT write skew (disjoint-writes requirement excludes it).
    trace = Trace(events=[
        _ev("a_r", "A", [("x", Op.READ)]),
        _ev("a_w", "A", [("x", Op.WRITE)]),
        _ev("b_r", "B", [("x", Op.READ)]),
        _ev("b_w", "B", [("x", Op.WRITE)]),
    ])
    assert detect_write_skew(trace) == []


def test_single_agent_has_no_write_skew():
    trace = Trace(events=[
        _ev("a", "A", [("x", Op.READ)]),
        _ev("b", "A", [("y", Op.WRITE)]),
    ])
    assert detect_write_skew(trace) == []
