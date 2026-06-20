# lapse/provoke/from_trace.py
from __future__ import annotations

from lapse.hb import HappensBefore
from lapse.model import Event, Op, Trace
from lapse.provoke.engine import DEFAULT_SEEDS, ProvokeResult, provoke
from lapse.provoke.serializability import Transaction
from lapse.provoke.world import World
from lapse.resolve import resolve_trace


def _reads(e: Event, r: str) -> bool:
    return any(a.resource_id == r and a.op is Op.READ for a in e.accesses)


def _writes(e: Event, r: str) -> bool:
    return any(a.resource_id == r and a.op is Op.WRITE for a in e.accesses)


def _resources(trace: Trace) -> list[str]:
    return sorted({a.resource_id for e in trace.events for a in e.accesses})


def _mutually_concurrent(hb: HappensBefore, events: list[Event]) -> list[Event]:
    """Greedy: anchor on the first event, keep those concurrent with it."""
    if not events:
        return []
    anchor = events[0]
    return [anchor] + [e for e in events[1:] if hb.concurrent(anchor.id, e.id)]


def _conflict_group(trace: Trace) -> "tuple[list[Event], str] | None":
    """The first resource with >=2 mutually-concurrent read-modify-write events,
    and that event group. Assumes the trace is already resolved."""
    hb = HappensBefore(trace)
    for r in _resources(trace):
        rmw = [e for e in trace.events if _reads(e, r) and _writes(e, r)]
        conc = _mutually_concurrent(hb, rmw)
        if len(conc) >= 2:
            return conc, r
    return None


def provoke_from_trace(trace: Trace, seeds=range(DEFAULT_SEEDS)) -> ProvokeResult:
    """Explore interleavings of a captured run's concurrent read-modify-write
    operations in the abstract resource model. No real side effects are executed.

    Returns PROVOKED races re-keyed to the real captured events, or an empty
    ProvokeResult when there is no concurrent RMW conflict group.
    """
    resolve_trace(trace)
    grp = _conflict_group(trace)
    if grp is None:
        return ProvokeResult(violations=[], runs=0, detection_probability=0.0)
    group, resource = grp

    res = resource  # bind for closures

    def branch_factory(world: World, b: int):
        async def branch():
            v = await world.read(b, res)
            await world.write(b, res, (v or 0) + 1)
        return branch

    def _apply(store: dict) -> None:
        store[res] = store.get(res, 0) + 1

    transactions = [Transaction(branch_id=i, apply=_apply) for i in range(len(group))]
    result = provoke(
        branch_factory=branch_factory,
        transactions=transactions,
        initial_state={res: 0},
        resource_id=res,
        n_branches=len(group),
        seeds=seeds,
    )

    # Re-key the synthetic provoke races to the real captured events.
    a_id, b_id = group[0].id, group[1].id
    for violation in result.violations:
        for race in violation.races:
            race.resource_id = res
            race.event_a_id = a_id
            race.event_b_id = b_id
    return result
