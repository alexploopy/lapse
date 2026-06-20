from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class Transaction:
    branch_id: int
    apply: Callable[[dict[str, Any]], None]  # re-runs the branch logic on a serial store


@dataclass
class SerialResult:
    order: tuple[int, ...]
    final_state: dict[str, Any]


def serial_outcomes(txns: list[Transaction], initial: dict[str, Any]) -> list[SerialResult]:
    results: list[SerialResult] = []
    for order in itertools.permutations(range(len(txns))):
        store = dict(initial)
        for idx in order:
            txns[idx].apply(store)
        results.append(SerialResult(tuple(txns[i].branch_id for i in order), dict(store)))
    return results


@dataclass
class SerializabilityVerdict:
    serializable: bool
    observed_state: dict[str, Any]
    explaining_orders: list[tuple[int, ...]]
    all_serial_states: list[dict[str, Any]]


def check_serializable(
    txns: list[Transaction],
    initial: dict[str, Any],
    observed_state: dict[str, Any],
) -> SerializabilityVerdict:
    """Check whether ``observed_state`` is reachable by some serial execution of ``txns``.

    Note: comparison is against the FULL final state dict, so the caller's ``apply``
    transaction model must cover exactly the resources the branches write — an unmodeled
    write can cause a spurious non-serializable verdict.
    """
    outcomes = serial_outcomes(txns, initial)
    explaining = [o.order for o in outcomes if o.final_state == observed_state]
    return SerializabilityVerdict(
        serializable=bool(explaining),
        observed_state=dict(observed_state),
        explaining_orders=explaining,
        all_serial_states=[o.final_state for o in outcomes],
    )
