from __future__ import annotations

from evaluation.sim.bank import Bank


def _bank():
    b = Bank()
    b.create_account(1, 100)
    b.create_account(2, 0)
    return b


def test_read_write_roundtrip():
    b = _bank()
    assert b.read_balance(1) == 100
    b.write_balance(1, 130)
    assert b.read_balance(1) == 130


def test_atomic_add_is_cumulative():
    b = _bank()
    b.atomic_add(1, 10)
    b.atomic_add(1, 10)
    assert b.read_balance(1) == 120


def test_ledger_idempotency():
    b = _bank()
    assert b.ledger_insert_if_absent("t1", 1, 10) is True   # first time
    assert b.ledger_insert_if_absent("t1", 1, 10) is False  # duplicate suppressed
    assert b.ledger_insert_if_absent("t2", 1, 10) is True


def test_balances_and_total():
    b = _bank()
    assert b.balances() == {1: 100, 2: 0}
    assert b.total() == 100
