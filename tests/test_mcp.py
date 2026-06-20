from __future__ import annotations

import asyncio
from types import SimpleNamespace

from lapse.model import Op, Trace
from lapse.mcp import record_tool_call, RecordingMiddleware


def test_record_tool_call_resolves_and_appends():
    trace = Trace()
    ev = record_tool_call(trace, "charge_card", {"customer_id": "c1"}, result={"ok": True})
    assert trace.events == [ev]
    assert ev.tool_name == "charge_card"
    assert ev.accesses and ev.accesses[0].op is Op.WRITE  # heuristic: charge => write
    assert ev.parent_id == "root"


def test_middleware_records_around_call_next():
    trace = Trace()
    mw = RecordingMiddleware(trace)

    async def call_next(ctx):
        return {"ok": True}

    ctx = SimpleNamespace(message=SimpleNamespace(name="update_order", arguments={"id": 7}))
    result = asyncio.run(mw.on_call_tool(ctx, call_next))
    assert result == {"ok": True}
    assert len(trace.events) == 1
    assert trace.events[0].tool_name == "update_order"
    assert trace.events[0].args == {"id": 7}


def test_middleware_constructs_without_fastmcp():
    # must not import fastmcp at module load / construction
    assert RecordingMiddleware().trace is not None
