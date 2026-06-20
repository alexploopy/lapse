from __future__ import annotations

import pytest

pytest.importorskip("langgraph")


@pytest.mark.lapse_known_race("tool://deposit/1")
def test_known_race_is_allowed(lapse_capture):
    from lapse.model import Event, Op, ResourceAccess, Trace
    from lapse.pytest_plugin import assert_no_races

    def rmw(eid):
        return Event(
            id=eid,
            tool_name="deposit",
            args={"account": 1},
            parent_id="t",
            turn=0,
            accesses=(
                ResourceAccess("tool://deposit/1", Op.READ, "heuristic"),
                ResourceAccess("tool://deposit/1", Op.WRITE, "heuristic"),
            ),
        )

    # The marker-aware fixture populates handler.allow; assert_no_races honors it.
    assert_no_races(Trace(events=[rmw("a"), rmw("b")]), allow=lapse_capture.allow)


def test_no_marker_still_raises(lapse_capture):
    """Without the marker, a racy trace should still raise."""
    from lapse.model import Event, Op, ResourceAccess, Trace
    from lapse.pytest_plugin import assert_no_races

    def rmw(eid):
        return Event(
            id=eid,
            tool_name="deposit",
            args={"account": 1},
            parent_id="t",
            turn=0,
            accesses=(
                ResourceAccess("tool://deposit/1", Op.READ, "heuristic"),
                ResourceAccess("tool://deposit/1", Op.WRITE, "heuristic"),
            ),
        )

    # No marker -> handler.allow is empty -> assert_no_races raises
    with pytest.raises(AssertionError):
        assert_no_races(Trace(events=[rmw("a"), rmw("b")]), allow=lapse_capture.allow)
