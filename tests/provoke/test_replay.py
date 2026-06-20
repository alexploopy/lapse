from __future__ import annotations

import asyncio

from lapse.provoke.scheduler import Controller
from lapse.provoke.world import World


def _rmw_factory(world, bid):
    async def branch():
        v = await world.read(bid, "x")
        await world.write(bid, "x", (v or 0) + 10)
    return branch


def _run(schedule=None, seed=0):
    ctrl = Controller(seed=seed, n_branches=2, schedule=schedule)
    world = World(controller=ctrl, state={"x": 100})
    asyncio.run(ctrl.run([_rmw_factory(world, 0), _rmw_factory(world, 1)]))
    return ctrl, world


def test_explicit_schedule_reproduces_pct_run():
    # run once under PCT, capture the branch-release order, replay it explicitly
    ctrl, world = _run(seed=2)
    branch_order = [bid for bid, _ in ctrl.record.signature()]
    rctrl, rworld = _run(schedule=branch_order)
    assert [b for b, _ in rctrl.record.signature()] == branch_order
    assert rworld.state == world.state


def test_serial_schedule_is_clean():
    # run branch 0 fully then branch 1 fully => 100 -> 110 -> 120 (no lost update)
    _, world = _run(schedule=[0, 0, 1, 1])
    assert world.state["x"] == 120


def test_interleaved_schedule_loses_update():
    # both read before either writes => lost update => 110
    _, world = _run(schedule=[0, 1, 0, 1])
    assert world.state["x"] == 110
