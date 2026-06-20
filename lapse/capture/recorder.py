from __future__ import annotations

import time
from typing import Any, Optional

from lapse.model import DEFAULT_AGENT_ID, Event, Trace
from lapse.serde import call_key


class Recorder:
    """Framework-agnostic accumulation of tool-call Events into a Trace.

    Capture adapters (LangChain handler, OpenAI-Agents tracing processor) are
    thin translators that call start/end/error on a shared Recorder. Owns
    turn-stamping (per first-seen parent), precision-first retry linking, and
    build_trace ordering.
    """

    def __init__(self) -> None:
        self._events: dict[str, Event] = {}
        self._order: list[str] = []
        self._turn_of: dict[Optional[str], int] = {}
        self._next_turn: int = 0
        self._errored: dict[str, str] = {}    # call-key -> errored event id
        self._completed: dict[str, str] = {}  # call-key -> last completed event id

    def start(self, call_id: str, tool_name: str, args: dict, *,
              parent_id: Optional[str] = None, branch: Optional[str] = None,
              agent_id: str = DEFAULT_AGENT_ID, retry_signal: bool = False) -> None:
        if parent_id not in self._turn_of:
            self._turn_of[parent_id] = self._next_turn
            self._next_turn += 1
        key = call_key(tool_name, dict(args))
        retry_of = self._errored.get(key)
        if retry_of is None and retry_signal:
            retry_of = self._completed.get(key)
        event = Event(
            id=call_id,
            tool_name=tool_name,
            args=dict(args),
            t_start=time.time(),
            agent_id=agent_id,
            parent_id=parent_id,
            turn=self._turn_of[parent_id],
            branch=branch,
            retry_of=retry_of,
        )
        self._events[call_id] = event
        self._order.append(call_id)

    def end(self, call_id: str, result: Any) -> None:
        event = self._events.get(call_id)
        if event is not None:
            event.result = result
            event.t_end = time.time()
            key = call_key(event.tool_name, event.args)
            self._errored.pop(key, None)
            self._completed[key] = event.id

    def error(self, call_id: str, error: BaseException) -> None:
        event = self._events.get(call_id)
        if event is not None:
            event.error = str(error)
            event.t_end = time.time()
            key = call_key(event.tool_name, event.args)
            self._errored[key] = event.id
            self._completed[key] = event.id

    def build_trace(self) -> Trace:
        return Trace(events=[self._events[cid] for cid in self._order])
