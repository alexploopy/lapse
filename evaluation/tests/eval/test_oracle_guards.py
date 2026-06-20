from __future__ import annotations

from evaluation.sim.oracle import GUARD_NON_NEGATIVE, GUARD_NONE, expected_serial_balances


def test_guard_values_unchanged():
    assert GUARD_NONE == "none"
    assert GUARD_NON_NEGATIVE == "non_negative"


def test_non_negative_guard_refuses_overdraw():
    # a single -80 op on a balance of 100 applies; a second would overdraw and is refused
    ops = [(1, -80, "w0", GUARD_NON_NEGATIVE), (1, -80, "w1", GUARD_NON_NEGATIVE)]
    assert expected_serial_balances({1: 100}, ops) == {1: 20}


def test_none_guard_applies_unconditionally():
    ops = [(1, 10, "d0", GUARD_NONE), (1, 10, "d1", GUARD_NONE)]
    assert expected_serial_balances({1: 100}, ops) == {1: 120}
