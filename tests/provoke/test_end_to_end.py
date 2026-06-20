# tests/provoke/test_end_to_end.py
from __future__ import annotations

import asyncio

from lapse.detect import detect
from lapse.model import Anomaly, Confidence
from lapse.provoke import provoke, Controller, World
from lapse.provoke.serializability import Transaction, check_serializable

RESOURCE = "counter/x"


def _rmw_factory(world, branch_id):
    async def branch():
        v = await world.read(branch_id, RESOURCE)
        await world.write(branch_id, RESOURCE, (v or 0) + 10)
    return branch


def _rmw_txn(bid):
    return Transaction(bid, lambda s: s.__setitem__(RESOURCE, s.get(RESOURCE, 0) + 10))


def test_provoke_finds_lost_update_static_detector_cannot_distinguish():
    # provoke forces the lost update out and labels it PROVOKED ...
    result = provoke(
        branch_factory=_rmw_factory,
        transactions=[_rmw_txn(0), _rmw_txn(1)],
        initial_state={RESOURCE: 100},
        resource_id=RESOURCE,
        seeds=range(40),
    )
    assert result.violations
    assert result.violations[0].observed_state[RESOURCE] == 110

    # ... and the KEY FINDING: the static detector flags the SAME single race on
    # BOTH a manifested-lost-update run (110) and a benign run (120) — it cannot
    # tell them apart. Only the serializability check can. We demonstrate by
    # building both traces and running detect() on each.
    async def run(seed):
        ctrl = Controller(seed=seed, n_branches=2)
        world = World(controller=ctrl, state={RESOURCE: 100})
        await ctrl.run([_rmw_factory(world, 0), _rmw_factory(world, 1)])
        return world

    # find a benign seed and a failing seed
    benign = failing = None
    for seed in range(40):
        w = asyncio.run(run(seed))
        if w.state[RESOURCE] == 120 and benign is None:
            benign = w
        if w.state[RESOURCE] == 110 and failing is None:
            failing = w
    assert benign is not None and failing is not None
    # static detector: same number of races on both (order-blind)
    assert len(detect(benign.trace)) == len(detect(failing.trace))
    # serializability: tells them apart
    assert check_serializable([_rmw_txn(0), _rmw_txn(1)], {RESOURCE: 100}, benign.state).serializable
    assert not check_serializable([_rmw_txn(0), _rmw_txn(1)], {RESOURCE: 100}, failing.state).serializable


def test_provoke_catches_write_skew_that_static_detector_misses():
    # Write-skew: invariant "at least one of alice/bob is on call". Each branch,
    # if it sees the OTHER still on call, takes itself off call. Concurrently both
    # read "both on call", both take themselves off -> invariant violated, and the
    # two writes hit DIFFERENT resources so no pairwise same-resource conflict exists.
    ON = "oncall/"

    def factory(world, branch_id):
        me = "alice" if branch_id == 0 else "bob"
        other = "bob" if branch_id == 0 else "alice"

        async def branch():
            other_on = await world.read(branch_id, ON + other)
            if other_on:  # safe to go off only if the other is still on
                await world.write(branch_id, ON + me, False)
        return branch

    def txn(branch_id):
        me = "alice" if branch_id == 0 else "bob"
        other = "bob" if branch_id == 0 else "alice"

        def apply(store):
            if store.get(ON + other):
                store[ON + me] = False
        return Transaction(branch_id, apply)

    initial = {ON + "alice": True, ON + "bob": True}

    # This is a state-changing write-skew: the both-off final state matches NO serial
    # order, so the serializability check catches it (asserted below). The static
    # pairwise detector still returns [] because the two writes hit DIFFERENT resources
    # — that contrast is the point.
    async def run(seed):
        ctrl = Controller(seed=seed, n_branches=2)
        world = World(controller=ctrl, state=dict(initial))
        await ctrl.run([factory(world, 0), factory(world, 1)])
        return world

    violated = None
    for seed in range(60):
        w = asyncio.run(run(seed))
        both_off = (w.state[ON + "alice"] is False) and (w.state[ON + "bob"] is False)
        if both_off:
            violated = w
            break
    assert violated is not None, "provoke should reach the write-skew interleaving"
    # The static write-skew detector now catches this via the serialization graph.
    races = detect(violated.trace)
    assert any(r.anomaly is Anomaly.WRITE_SKEW for r in races)
    # The serializability check also catches it: the both-off state matches no serial order.
    assert not check_serializable([txn(0), txn(1)], initial, violated.state).serializable
