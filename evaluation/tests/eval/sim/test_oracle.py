from __future__ import annotations

from evaluation.sim.oracle import check, expected_serial_balances


def test_expected_applies_each_txn_once():
    # a duplicated txn_id is applied once (idempotency)
    ops = [(1, 10, "t1", "none"), (1, 10, "t1", "none"), (1, 5, "t2", "none")]
    assert expected_serial_balances({1: 100}, ops) == {1: 115}


def test_expected_respects_non_negative_guard():
    # serial withdrawals: second is refused (would overdraw)
    ops = [(1, -80, "w1", "non_negative"), (1, -80, "w2", "non_negative")]
    assert expected_serial_balances({1: 100}, ops) == {1: 20}


def test_check_flags_state_diff():
    v = check({1: 110}, {1: 120})
    assert v.harm is True and any("state diff" in r for r in v.reasons)


def test_check_flags_negative_balance():
    v = check({1: -60}, {1: -60})  # matches expected but still illegal
    assert v.harm is True and any("negative" in r for r in v.reasons)


def test_check_clean_when_matching_and_non_negative():
    assert check({1: 120, 2: 0}, {1: 120, 2: 0}).harm is False
