from __future__ import annotations

from lapse.model import Anomaly, Confidence, Event, Op, Race, ResourceAccess, Severity, Trace
from lapse.report import langgraph_remedy_for, render_race


def _ev(eid, branch=None, turn=0, agent_id="main"):
    return Event(id=eid, tool_name="charge", args={"customer": 42}, parent_id="turn",
                 turn=turn, branch=branch, agent_id=agent_id,
                 accesses=(ResourceAccess("tool://charge/42", Op.WRITE, "test"),))


def _race(anom=Anomaly.WRITE_WRITE):
    return Race(anom, "tool://charge/42", "a", "b", Confidence.OBSERVED, Severity.HIGH)


def test_conflict_shows_node_and_turn_not_just_uuid():
    out = render_race(_race(), Trace(events=[_ev("a", branch="fanout:0", turn=1),
                                             _ev("b", branch="fanout:1", turn=1)]))
    assert "node=fanout:0" in out and "node=fanout:1" in out
    assert "turn=1" in out


def test_location_falls_back_to_agent_then_id():
    out = render_race(_race(), Trace(events=[_ev("a", agent_id="worker-1"),
                                             _ev("b", agent_id="worker-2")]))
    assert "node=worker-1" in out and "node=worker-2" in out
    # the raw id stays available as a secondary detail
    assert "id=a" in out and "id=b" in out


def test_langgraph_remedy_present_for_each_anomaly():
    for anom in Anomaly:
        assert "LangGraph" in langgraph_remedy_for(anom)
    out = render_race(_race(Anomaly.NON_IDEMPOTENT_RETRY),
                      Trace(events=[_ev("a"), _ev("b")]))
    assert "In LangGraph:" in out
