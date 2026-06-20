from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from lapse.model import Anomaly, Confidence, Race, Severity
from lapse.provoke.scheduler import (
    Controller,
    DEFAULT_MAX_STEPS,
    DEFAULT_N_BRANCHES,
    DEFAULT_PCT_DEPTH,
)
from lapse.provoke.serializability import Transaction, check_serializable
from lapse.provoke.world import World

BranchFactory = Callable[[World, int], Callable[[], Awaitable]]

DEFAULT_SEEDS = 50  # number of seeded interleavings explored by default


def preemptions(signature: tuple[tuple[int, int], ...]) -> int:
    """Number of context switches (consecutive steps run by different branches)."""
    return sum(1 for i in range(1, len(signature)) if signature[i][0] != signature[i - 1][0])


@dataclass
class Violation:
    seed: int
    signature: tuple[tuple[int, int], ...]
    observed_state: dict[str, Any]
    races: list[Race]

    @property
    def schedule(self) -> list[int]:
        return [bid for bid, _ in self.signature]


@dataclass
class ProvokeResult:
    violations: list[Violation] = field(default_factory=list)
    runs: int = 0
    detection_probability: float = 0.0

    @property
    def minimal_violation(self) -> "Violation | None":
        if not self.violations:
            return None
        return min(
            self.violations,
            key=lambda v: (preemptions(v.signature), len(v.signature), v.seed),
        )


async def _run_one(branch_factory, n_branches, initial_state, seed, max_steps, depth):
    ctrl = Controller(seed=seed, n_branches=n_branches, max_steps=max_steps, depth=depth)
    world = World(controller=ctrl, state=dict(initial_state))
    branches = [branch_factory(world, b) for b in range(n_branches)]
    await ctrl.run(branches)
    return ctrl, world


def provoke(
    branch_factory: BranchFactory,
    transactions: list[Transaction],
    initial_state: dict[str, Any],
    *,
    resource_id: str,
    n_branches: int = DEFAULT_N_BRANCHES,
    seeds=range(DEFAULT_SEEDS),
    max_steps: int = DEFAULT_MAX_STEPS,
    depth: int = DEFAULT_PCT_DEPTH,
) -> ProvokeResult:
    seeds = list(seeds)
    violations: list[Violation] = []
    for seed in seeds:
        ctrl, world = asyncio.run(
            _run_one(branch_factory, n_branches, initial_state, seed, max_steps, depth)
        )
        verdict = check_serializable(transactions, initial_state, world.state)
        if not verdict.serializable:
            race = Race(
                anomaly=Anomaly.LOST_UPDATE,
                resource_id=resource_id,
                event_a_id=world.trace.events[0].id if world.trace.events else "",
                event_b_id=world.trace.events[-1].id if world.trace.events else "",
                confidence=Confidence.PROVOKED,
                severity=Severity.HIGH,
            )
            violations.append(
                Violation(
                    seed=seed,
                    signature=ctrl.record.signature(),
                    observed_state=dict(world.state),
                    races=[race],
                )
            )
    runs = len(seeds)
    return ProvokeResult(
        violations=violations,
        runs=runs,
        detection_probability=(len(violations) / runs if runs else 0.0),
    )
