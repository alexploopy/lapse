from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from lapse.model import Event, Trace
from lapse.provoke.engine import provoke
from lapse.provoke.from_trace import _conflict_group
from lapse.provoke.serializability import Transaction
from lapse.provoke.world import World
from lapse.resolve import resolve_trace


@dataclass
class MinimalRepro:
    resource: str
    witness_events: tuple[Event, ...]
    group_before: int
    group_after: int
    steps_before: int
    steps_after: int
    minimal_schedule: tuple[int, ...]
    essence: str


def _violates(resource: str, n: int) -> "tuple[bool, int, tuple[int, ...]]":
    """Provoke n concurrent counter-increments on `resource`; return
    (did_violate, steps_of_minimal_violation, its_schedule)."""
    res = resource

    def branch_factory(world: World, b: int):
        async def branch():
            v = await world.read(b, res)
            await world.write(b, res, (v or 0) + 1)
        return branch

    def _apply(store: dict) -> None:
        store[res] = store.get(res, 0) + 1

    result = provoke(
        branch_factory=branch_factory,
        transactions=[Transaction(branch_id=i, apply=_apply) for i in range(n)],
        initial_state={res: 0},
        resource_id=res,
        n_branches=n,
    )
    mv = result.minimal_violation
    if mv is None:
        return False, 0, ()
    return True, len(mv.signature), tuple(mv.schedule)


def _minimal_schedule(resource: str, n: int) -> tuple[int, ...]:
    """A confirmed 1-minimal witness interleaving for n concurrent increments:
    the fewest-preemption schedule that still loses an update."""
    ok, _, sched = _violates(resource, n)
    return sched if ok else ()


def minimize_from_trace(trace: Trace, seed: Optional[int] = None) -> Optional[MinimalRepro]:
    """Reduce a conflicting trace to its minimal reproduction.

    Parameters
    ----------
    trace:
        The recorded trace to minimise.
    seed:
        The seed from the user's original failing run.  It is stored in the
        returned ``MinimalRepro`` for the CLI repro line (Task 3 passes
        ``seed=seed`` here) but is *not* threaded into the abstract minimisation
        logic: ``_violates`` / ``provoke`` sweep DEFAULT_SEEDS internally and
        re-derive the violation independently of the original seed.
    """
    resolve_trace(trace)
    grp = _conflict_group(trace)
    if grp is None:
        return None
    group, resource = grp
    ok_full, steps_before, _ = _violates(resource, len(group))
    if not ok_full:
        return None

    # Group-size ddmin: smallest subset size (>=2) that still violates.
    # Capture (ok, steps, sched) from the breaking iteration to avoid a
    # redundant second call to _violates for the same k.
    n = len(group)
    ok_min: bool = False
    steps_after: int = 0
    min_sched: tuple[int, ...] = ()
    k = 2
    while k <= n:
        ok_min, steps_after, min_sched = _violates(resource, k)
        if ok_min:
            break
        k += 1

    if not ok_min:
        return None

    witness = tuple(group[:k])
    min_sched = _minimal_schedule(resource, k)
    essence = (
        "a concurrent branch reads the pre-write value, so its write overwrites "
        "the other (lost update)"
    )
    return MinimalRepro(
        resource=resource,
        witness_events=witness,
        group_before=len(group),
        group_after=k,
        steps_before=steps_before,
        steps_after=steps_after,
        minimal_schedule=min_sched,
        essence=essence,
    )
