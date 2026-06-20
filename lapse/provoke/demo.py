from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from lapse.provoke.serializability import Transaction
from lapse.provoke.world import World

_BALANCE = "account/balance"
_AMOUNT = 10


@dataclass
class DemoSpec:
    branch_factory: Callable[[World, int], Callable[[], Awaitable]]
    transactions: list[Transaction]
    initial_state: dict[str, Any]
    resource_id: str
    n_branches: int = 2


def lost_update_demo() -> DemoSpec:
    """Two concurrent 'checkout' branches each read the balance and write back
    balance + AMOUNT. The serializable result is +2*AMOUNT; the lost-update
    interleaving applies only one increment."""

    def branch_factory(world: World, branch_id: int):
        async def branch():
            bal = await world.read(branch_id, _BALANCE)
            await world.write(branch_id, _BALANCE, (bal or 0) + _AMOUNT)
        return branch

    def txn(branch_id: int) -> Transaction:
        return Transaction(
            branch_id,
            lambda s: s.__setitem__(_BALANCE, s.get(_BALANCE, 0) + _AMOUNT),
        )

    return DemoSpec(
        branch_factory=branch_factory,
        transactions=[txn(0), txn(1)],
        initial_state={_BALANCE: 100},
        resource_id=_BALANCE,
        n_branches=2,
    )


DEMOS: dict[str, Callable[[], DemoSpec]] = {
    "lost-update": lost_update_demo,
}
