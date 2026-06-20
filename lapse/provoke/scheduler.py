from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass, field
from typing import Awaitable, Callable

DEFAULT_N_BRANCHES = 2
DEFAULT_MAX_STEPS = 8
DEFAULT_PCT_DEPTH = 2          # PCT change-point budget (bug depth)
_MAX_SETTLE_ITERATIONS = 10000  # cooperative-scheduler deadlock guard


class ScheduleDivergence(RuntimeError):
    """Raised when an explicit replay schedule cannot be followed."""


class _BranchHandle:
    """Per-branch control: controller releases `go`; branch signals `parked`."""

    def __init__(self, branch_id: int):
        self.branch_id = branch_id
        self.go = asyncio.Event()
        self.parked = asyncio.Event()
        self.done = False
        self.ops = 0


# Per-task storage of the current branch handle (asyncio tasks are the "threads").
_CURRENT: dict[asyncio.Task, _BranchHandle] = {}


@dataclass
class Step:
    global_step: int
    branch_id: int
    branch_op_index: int


@dataclass
class ScheduleRecord:
    seed: int
    steps: list[Step] = field(default_factory=list)

    def signature(self) -> tuple[tuple[int, int], ...]:
        return tuple((s.branch_id, s.branch_op_index) for s in self.steps)


class Controller:
    """Owns the interleaving of N cooperating async branches (PCT scheduler)."""

    def __init__(self, seed: int, n_branches: int = DEFAULT_N_BRANCHES,
                 max_steps: int = DEFAULT_MAX_STEPS, depth: int = DEFAULT_PCT_DEPTH,
                 schedule: list[int] | None = None):
        self.seed = seed
        self.rng = random.Random(seed)
        self._handles: dict[int, _BranchHandle] = {}
        self.record = ScheduleRecord(seed=seed)
        # PCT: distinct random initial priorities; (depth-1) change points that
        # demote the running branch to force a preemption.
        self._priorities: dict[int, float] = {
            bid: self.rng.random() for bid in range(n_branches)
        }
        self._next_low = -1.0
        self.depth = depth
        self._change_points: dict[int, None] = {}
        if max_steps > 1:
            for _ in range(max(1, depth - 1)):
                self._change_points[self.rng.randint(1, max_steps - 1)] = None
        self._schedule = schedule

    def register(self, branch_id: int) -> _BranchHandle:
        h = _BranchHandle(branch_id)
        self._handles[branch_id] = h
        return h

    async def yield_point(self) -> None:
        task = asyncio.current_task()
        h = _CURRENT[task]
        h.parked.set()
        await h.go.wait()
        h.go.clear()
        h.ops += 1

    def _ready_branches(self) -> list[int]:
        return [bid for bid, h in self._handles.items() if h.parked.is_set() and not h.done]

    def _pick(self, global_step: int, ready: list[int]) -> int:
        if self._schedule is not None:
            if global_step >= len(self._schedule):
                raise ScheduleDivergence(
                    f"explicit schedule exhausted at step {global_step}"
                )
            bid = self._schedule[global_step]
            if bid not in ready:
                raise ScheduleDivergence(
                    f"scheduled branch {bid} not ready at step {global_step} (ready={ready})"
                )
            return bid
        if global_step in self._change_points:
            victim = max(ready, key=lambda b: self._priorities[b])
            self._priorities[victim] = self._next_low
            self._next_low -= 1.0
        return max(ready, key=lambda b: self._priorities[b])

    async def run(self, branches: list[Callable[[], Awaitable]]) -> None:
        tasks: list[asyncio.Task] = []
        for i, factory in enumerate(branches):
            h = self.register(i)
            task = asyncio.ensure_future(factory())
            _CURRENT[task] = h
            tasks.append(task)
        try:
            global_step = 0
            while True:
                await self._settle(tasks)
                ready = self._ready_branches()
                if not ready:
                    break
                bid = self._pick(global_step, ready)
                h = self._handles[bid]
                h.parked.clear()
                self.record.steps.append(Step(global_step, bid, h.ops))
                global_step += 1
                h.go.set()
            await asyncio.gather(*tasks)
        finally:
            for t in tasks:
                _CURRENT.pop(t, None)

    async def _settle(self, tasks: list[asyncio.Task]) -> None:
        for _ in range(_MAX_SETTLE_ITERATIONS):
            progressed = False
            for t in tasks:
                h = _CURRENT[t]
                if t.done() and not h.done:
                    h.done = True
                    if t.exception() is not None:
                        raise t.exception()
                    progressed = True
            pending = [t for t in tasks if not _CURRENT[t].done]
            if all(_CURRENT[t].parked.is_set() for t in pending):
                return
            await asyncio.sleep(0)
            if progressed:
                continue
        raise RuntimeError("scheduler failed to settle (deadlock?)")
