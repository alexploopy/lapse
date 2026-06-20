from __future__ import annotations

from lapse.model import Anomaly, Confidence
from lapse.provoke.serializability import Transaction
from lapse.provoke import provoke

RESOURCE = "counter/x"


def _rmw_branch_factory(world, branch_id):
    async def branch():
        v = await world.read(branch_id, RESOURCE)
        await world.write(branch_id, RESOURCE, v + 10)  # yield point between read & write
    return branch


def _rmw_txn(branch_id):
    def apply(store):
        store[RESOURCE] = store.get(RESOURCE, 0) + 10
    return Transaction(branch_id=branch_id, apply=apply)


def test_provoke_forces_and_reports_lost_update():
    result = provoke(
        branch_factory=_rmw_branch_factory,
        transactions=[_rmw_txn(0), _rmw_txn(1)],
        initial_state={RESOURCE: 100},
        resource_id=RESOURCE,
        seeds=range(30),
    )
    assert result.violations, "provoke should force the lost update out under some seed"
    v = result.violations[0]
    assert v.observed_state[RESOURCE] == 110  # the lost update (serial order requires 120)
    assert v.races[0].anomaly is Anomaly.LOST_UPDATE
    assert v.races[0].confidence is Confidence.PROVOKED
    assert 0.0 < result.detection_probability <= 1.0


def test_violation_is_reproducible_by_seed():
    result = provoke(
        branch_factory=_rmw_branch_factory,
        transactions=[_rmw_txn(0), _rmw_txn(1)],
        initial_state={RESOURCE: 100},
        resource_id=RESOURCE,
        seeds=range(30),
    )
    seed = result.violations[0].seed
    sig = result.violations[0].signature
    rerun = provoke(
        branch_factory=_rmw_branch_factory,
        transactions=[_rmw_txn(0), _rmw_txn(1)],
        initial_state={RESOURCE: 100},
        resource_id=RESOURCE,
        seeds=[seed],
    )
    assert rerun.violations
    assert rerun.violations[0].signature == sig
    assert rerun.violations[0].observed_state[RESOURCE] == 110


def test_clean_agent_has_no_violations():
    # Two branches writing DIFFERENT resources never conflict -> always serializable.
    def factory(world, branch_id):
        async def branch():
            await world.write(branch_id, f"k/{branch_id}", branch_id)
        return branch

    def txn(branch_id):
        return Transaction(branch_id, lambda s, b=branch_id: s.__setitem__(f"k/{b}", b))

    result = provoke(
        branch_factory=factory,
        transactions=[txn(0), txn(1)],
        initial_state={},
        resource_id="k/0",
        seeds=range(20),
    )
    assert result.violations == []
    assert result.detection_probability == 0.0
