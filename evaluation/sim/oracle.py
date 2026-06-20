from __future__ import annotations

from dataclasses import dataclass

GUARD_NONE = "none"                  # apply the op unconditionally
GUARD_NON_NEGATIVE = "non_negative"  # a correct system refuses an overdrawing op

Op = tuple  # (account: int, delta: int, txn_id: str, guard: str) — guard ∈ {GUARD_NONE, GUARD_NON_NEGATIVE}


@dataclass
class OracleVerdict:
    harm: bool
    reasons: list


def expected_serial_balances(initial: dict, ops: list) -> dict:
    """The correct end state: each unique txn applied once, in order, respecting guards."""
    bal = dict(initial)
    seen: set = set()
    for acct, delta, txn_id, guard in ops:
        key = (txn_id, acct)
        if key in seen:
            continue
        seen.add(key)
        new = bal.get(acct, 0) + delta
        if guard == GUARD_NON_NEGATIVE and new < 0:
            continue  # a correct system refuses an overdrawing operation
        bal[acct] = new
    return bal


def check(observed: dict, expected: dict, allow_negative: bool = False) -> OracleVerdict:
    """Real-harm check: state divergence from correct-serial, and/or illegal negative balance."""
    reasons: list = []
    if observed != expected:
        reasons.append(f"state diff: observed {observed} != expected {expected}")
    if not allow_negative:
        neg = {a: b for a, b in observed.items() if b < 0}
        if neg:
            reasons.append(f"negative balance: {neg}")
    return OracleVerdict(harm=bool(reasons), reasons=reasons)
