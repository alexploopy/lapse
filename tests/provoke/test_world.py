from __future__ import annotations

import asyncio

from lapse.model import Op
from lapse.provoke.world import World, HistoryEntry


class _StubController:
    async def yield_point(self) -> None:
        return None


def test_read_records_event_and_history():
    w = World(controller=_StubController(), state={"counter/x": 100})
    val = asyncio.run(w.read(0, "counter/x"))
    assert val == 100
    assert w.history == [HistoryEntry(Op.READ, "counter/x", 0, value_read=100)]
    assert len(w.trace.events) == 1
    ev = w.trace.events[0]
    assert ev.accesses[0].op is Op.READ
    assert ev.accesses[0].resource_id == "counter/x"
    assert ev.parent_id == "root"
    assert ev.agent_id == "branch-0"


def test_write_updates_state_and_records():
    w = World(controller=_StubController(), state={"counter/x": 100})
    asyncio.run(w.write(1, "counter/x", 110))
    assert w.state["counter/x"] == 110
    assert w.history[-1] == HistoryEntry(Op.WRITE, "counter/x", 1, value_written=110)
    assert w.trace.events[-1].accesses[0].op is Op.WRITE


def test_distinct_event_ids():
    w = World(controller=_StubController(), state={"x": 0})
    asyncio.run(w.read(0, "x"))
    asyncio.run(w.write(0, "x", 1))
    ids = [e.id for e in w.trace.events]
    assert len(ids) == len(set(ids))
