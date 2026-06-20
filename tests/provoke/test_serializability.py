from __future__ import annotations

from lapse.provoke.serializability import Transaction, check_serializable


def _increment_txn(branch_id: int, key: str, by: int) -> Transaction:
    def apply(store):
        store[key] = store.get(key, 0) + by
    return Transaction(branch_id=branch_id, apply=apply)


def test_lost_update_outcome_is_not_serializable():
    txns = [_increment_txn(0, "x", 10), _increment_txn(1, "x", 10)]
    # observed final 110 (a lost update) cannot come from any serial order (both serial orders give 120)
    verdict = check_serializable(txns, {"x": 100}, {"x": 110})
    assert verdict.serializable is False
    assert verdict.explaining_orders == []


def test_correct_outcome_is_serializable():
    txns = [_increment_txn(0, "x", 10), _increment_txn(1, "x", 10)]
    verdict = check_serializable(txns, {"x": 100}, {"x": 120})
    assert verdict.serializable is True
    assert len(verdict.explaining_orders) == 2  # both orders give 120


def test_order_dependent_outcome_is_serializable_for_either_order():
    # branch 0 sets x=1; branch 1 sets x=2. Observed x=2 is explained by order (0,1).
    t0 = Transaction(0, lambda s: s.__setitem__("x", 1))
    t1 = Transaction(1, lambda s: s.__setitem__("x", 2))
    verdict = check_serializable([t0, t1], {"x": 0}, {"x": 2})
    assert verdict.serializable is True
    assert (0, 1) in verdict.explaining_orders
