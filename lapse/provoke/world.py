from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

from lapse.model import Event, Op, PROVENANCE_TEST, ResourceAccess, ROOT_PARENT_ID, Trace


@dataclass
class HistoryEntry:
    """One concrete operation that actually executed, in real-time order."""

    op: Op
    resource_id: str
    branch_id: int
    value_read: Any = None
    value_written: Any = None


@dataclass
class World:
    """A controllable key-value store that records a Lapse Trace + history."""

    controller: Any
    state: dict[str, Any] = field(default_factory=dict)
    history: list[HistoryEntry] = field(default_factory=list)
    trace: Trace = field(default_factory=Trace)
    _ids: "itertools.count" = field(default_factory=lambda: itertools.count(1))

    def _record_event(self, branch_id: int, tool_name: str, args: dict,
                      op: Op, resource_id: str, result: Any) -> None:
        self.trace.events.append(
            Event(
                id=f"b{branch_id}-{next(self._ids)}",
                tool_name=tool_name,
                args=args,
                result=result,
                agent_id=f"branch-{branch_id}",
                parent_id=ROOT_PARENT_ID,  # branches fork from root => concurrent in HB
                accesses=(ResourceAccess(resource_id, op, PROVENANCE_TEST),),
            )
        )

    async def read(self, branch_id: int, resource_id: str) -> Any:
        await self.controller.yield_point()
        val = self.state.get(resource_id)
        self.history.append(HistoryEntry(Op.READ, resource_id, branch_id, value_read=val))
        self._record_event(branch_id, f"read_{resource_id}", {"id": resource_id},
                           Op.READ, resource_id, val)
        return val

    async def write(self, branch_id: int, resource_id: str, value: Any) -> None:
        await self.controller.yield_point()
        self.state[resource_id] = value
        self.history.append(HistoryEntry(Op.WRITE, resource_id, branch_id, value_written=value))
        self._record_event(branch_id, f"write_{resource_id}", {"id": resource_id, "value": value},
                           Op.WRITE, resource_id, value)
