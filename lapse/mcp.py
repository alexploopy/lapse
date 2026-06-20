from __future__ import annotations

from typing import Any

from lapse.model import Event, ROOT_PARENT_ID, Trace
from lapse.resolve import resolve
from lapse.serde import DEFAULT_TOOL_NAME, jsonable


def record_tool_call(
    trace: Trace,
    name: str,
    args: dict | None,
    result: Any = None,
    *,
    call_id: str | None = None,
    agent_id: str = "mcp",
) -> Event:
    """Build, resolve, and append an Event for one MCP tool call."""
    event = Event(
        id=call_id or f"mcp-{len(trace.events) + 1}",
        tool_name=name,
        args=dict(args or {}),
        result=result,
        agent_id=agent_id,
        parent_id=ROOT_PARENT_ID,
    )
    event.accesses = resolve(event)
    trace.events.append(event)
    return event


class RecordingMiddleware:
    """FastMCP-compatible middleware that records every tool call into a Lapse Trace.

    Wire into a FastMCP proxy with `proxy.add_middleware(RecordingMiddleware(trace))`.
    FastMCP is NOT required to construct or unit-test this class; it is only needed
    to attach to a live server. The context is duck-typed: we read
    `context.message.name` and `context.message.arguments`.
    """

    def __init__(self, trace: Trace | None = None) -> None:
        self.trace = trace if trace is not None else Trace()

    async def on_call_tool(self, context: Any, call_next: Any) -> Any:
        result = await call_next(context)
        message = getattr(context, "message", None)
        name = getattr(message, "name", DEFAULT_TOOL_NAME)
        args = getattr(message, "arguments", None) or {}
        record_tool_call(self.trace, name, args, result=jsonable(result))
        return result
