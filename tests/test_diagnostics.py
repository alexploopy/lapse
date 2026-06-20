from __future__ import annotations

from lapse.diagnostics import resolution_warnings
from lapse.model import Event, Op, ResourceAccess, Trace


def _ev(eid, tool, rid, prov, turn=0):
    return Event(id=eid, tool_name=tool, parent_id="turn", turn=turn,
                 accesses=(ResourceAccess(rid, Op.WRITE, prov),))


def test_warns_when_same_tool_same_turn_resolve_to_different_heuristic_ids():
    t = Trace(events=[
        _ev("a", "transfer", "tool://transfer/1", "heuristic"),
        _ev("b", "transfer", "tool://transfer/2", "heuristic"),
    ])
    warns = resolution_warnings(t)
    assert len(warns) == 1 and "transfer" in warns[0] and "@reads" in warns[0]


def test_no_warning_for_declared_provenance():
    t = Trace(events=[
        _ev("a", "transfer", "sql:acct/1", "declared"),
        _ev("b", "transfer", "sql:acct/2", "declared"),
    ])
    assert resolution_warnings(t) == []


def test_no_warning_when_ids_agree():
    t = Trace(events=[
        _ev("a", "deposit", "tool://deposit/1", "heuristic"),
        _ev("b", "deposit", "tool://deposit/1", "heuristic"),
    ])
    assert resolution_warnings(t) == []


def test_single_multiresource_call_does_not_warn():
    """A single event that touches two distinct inferred ids must NOT warn.

    The two ids are intentionally distinct (e.g. from_account vs to_account);
    the heuristic-divergence warning only applies when two *separate* events
    in the same (tool, turn) group resolve to different ids.
    """
    from lapse.resolve import resolve_trace
    t = Trace(events=[Event(id="e1", tool_name="transfer",
                            args={"from_account": 1, "to_account": 9}, turn=0)])
    resolve_trace(t)
    assert resolution_warnings(t) == []
