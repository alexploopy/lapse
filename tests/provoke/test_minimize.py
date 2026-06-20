from __future__ import annotations

from lapse.model import Event, Op, ResourceAccess, Trace
from lapse.provoke.minimize import MinimalRepro, minimize_from_trace


def _rmw(eid: str, rid: str = "tool://deposit/1") -> Event:
    # a read-modify-write on one resource, parented to one turn so HB sees them concurrent
    return Event(id=eid, tool_name="deposit", args={"account": 1, "amount": 10},
                 parent_id="turn", turn=0,
                 accesses=(ResourceAccess(rid, Op.READ, "test"),
                           ResourceAccess(rid, Op.WRITE, "test")))


def test_minimize_reduces_group_to_two_with_real_witness():
    trace = Trace(events=[_rmw(f"e{i}") for i in range(5)])   # 5 concurrent RMW -> race
    mr = minimize_from_trace(trace)
    assert isinstance(mr, MinimalRepro)
    assert mr.group_before == 5
    assert mr.group_after == 2
    assert len(mr.witness_events) == 2
    assert {e.id for e in mr.witness_events} <= {f"e{i}" for i in range(5)}
    assert mr.resource == "tool://deposit/1"
    assert mr.steps_after <= mr.steps_before
    assert mr.steps_after >= 1


def test_minimize_returns_none_without_conflict():
    # distinct resources -> no concurrent conflict group
    trace = Trace(events=[_rmw("a", "tool://deposit/1"), _rmw("b", "tool://deposit/2")])
    assert minimize_from_trace(trace) is None


def test_conflict_group_helper_matches_provoke():
    from lapse.provoke.from_trace import _conflict_group
    from lapse.resolve import resolve_trace

    trace = Trace(events=[_rmw(f"e{i}") for i in range(3)])
    resolve_trace(trace)
    grp = _conflict_group(trace)
    assert grp is not None
    events, resource = grp
    assert resource == "tool://deposit/1"
    assert len(events) >= 2


def test_minimal_schedule_is_a_real_lost_update_and_serial_is_not():
    # The minimal schedule, replayed deterministically, must still LOSE an update;
    # the strictly serial order (each branch finishes before the next) must NOT.
    import asyncio
    from lapse.provoke.scheduler import Controller
    from lapse.provoke.world import World
    from lapse.provoke.serializability import Transaction, check_serializable

    res = "tool://deposit/1"

    def make(schedule):
        ctrl = Controller(seed=0, n_branches=2, schedule=list(schedule))
        world = World(controller=ctrl, state={res: 0})
        def _apply(store): store[res] = store.get(res, 0) + 1
        def branch_factory(b):
            async def branch():
                v = await world.read(b, res)
                await world.write(b, res, (v or 0) + 1)
            return branch
        asyncio.run(ctrl.run([branch_factory(0), branch_factory(1)]))
        txns = [Transaction(branch_id=i, apply=_apply) for i in range(2)]
        return check_serializable(txns, {res: 0}, world.state).serializable

    from lapse.provoke.minimize import _minimal_schedule
    sched = _minimal_schedule(res, 2)
    assert make(sched) is False           # minimal interleaving loses an update
    assert make([0, 0, 1, 1]) is True     # serial order is serializable (1-minimality witness)


def test_essence_names_the_lost_update():
    trace = Trace(events=[_rmw(f"e{i}") for i in range(4)])
    mr = minimize_from_trace(trace)
    assert "lost update" in mr.essence.lower()
