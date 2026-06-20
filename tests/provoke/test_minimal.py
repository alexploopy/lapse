from __future__ import annotations

from lapse.provoke.engine import preemptions
from lapse.provoke.serializability import Transaction
from lapse.provoke import provoke

RESOURCE = "counter/x"


def _rmw_factory(world, bid):
    async def branch():
        v = await world.read(bid, RESOURCE)
        await world.write(bid, RESOURCE, (v or 0) + 10)
    return branch


def _txn(bid):
    return Transaction(bid, lambda s: s.__setitem__(RESOURCE, s.get(RESOURCE, 0) + 10))


def test_preemptions_counts_context_switches():
    assert preemptions(((0, 0), (0, 1), (1, 0), (1, 1))) == 1  # one switch 0->1
    assert preemptions(((0, 0), (1, 0), (0, 1), (1, 1))) == 3  # 0->1->0->1


def test_minimal_violation_is_chosen_and_reproducible():
    result = provoke(
        branch_factory=_rmw_factory,
        transactions=[_txn(0), _txn(1)],
        initial_state={RESOURCE: 100},
        resource_id=RESOURCE,
        seeds=range(40),
    )
    mv = result.minimal_violation
    assert mv is not None
    assert mv.observed_state[RESOURCE] == 110
    assert isinstance(mv.schedule, list) and len(mv.schedule) == 4
    # it is the fewest-preemption violation found
    assert preemptions(mv.signature) == min(preemptions(v.signature) for v in result.violations)


def test_no_violations_means_no_minimal():
    def factory(world, bid):
        async def branch():
            await world.write(bid, f"k/{bid}", bid)
        return branch
    result = provoke(
        branch_factory=factory,
        transactions=[Transaction(0, lambda s: s.__setitem__("k/0", 0)),
                      Transaction(1, lambda s: s.__setitem__("k/1", 1))],
        initial_state={},
        resource_id="k/0",
        seeds=range(10),
    )
    assert result.minimal_violation is None
