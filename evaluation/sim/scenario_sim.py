from __future__ import annotations

import asyncio
from dataclasses import dataclass

from lapse.detect import detect
from evaluation.scenario import GroundTruth, Label, ScenarioResult
from evaluation.sim.bank import Bank
from evaluation.sim.oracle import GUARD_NON_NEGATIVE, GUARD_NONE, OracleVerdict, check, expected_serial_balances
from lapse.model import Event, Op, PROVENANCE_TEST, ResourceAccess, Trace
from lapse.provoke.scheduler import Controller


@dataclass(frozen=True)
class SimSpec:
    id: str
    pattern: str          # "lost_update" | "double_charge" | "transfer" | "overdraft"
    variant: str          # "racy" | "safe"
    n_branches: int = 2
    seed: int = 0


@dataclass
class SimResult:
    spec: SimSpec
    label: Label
    trace: Trace
    races: list
    observed: dict
    expected: dict
    oracle: OracleVerdict

    def as_scenario_result(self) -> ScenarioResult:
        return ScenarioResult(
            scenario_id=self.spec.id, tier="sim", backend="bank",
            ground_truth=GroundTruth(self.label), trace=self.trace, races=self.races,
        )


def _acct_resource(acct: int) -> str:
    return f"sql:accounts/{acct}"


def _event(eid: str, tool: str, acct: int, ops: tuple, *, parent: str = "turn",
           retry_of: str | None = None, idem: str | None = None) -> Event:
    """ops: tuple of Op (READ/WRITE) the tool performs on the account resource."""
    return Event(
        id=eid, tool_name=tool, args={"account": acct},
        parent_id=parent, retry_of=retry_of, idempotency_key=idem,
        accesses=tuple(ResourceAccess(_acct_resource(acct), op, PROVENANCE_TEST) for op in ops),
    )


# --- per-pattern definitions: (build branches, intended ops for the oracle, schedule) ---

def _lost_update(bank: Bank, trace: Trace, spec: SimSpec):
    bank.create_account(1, 100)
    racy = spec.variant == "racy"
    ops_for_oracle = [(1, 10, "d0", GUARD_NONE), (1, 10, "d1", GUARD_NONE)]

    def make(branch_id: int):
        async def branch(ctrl: Controller):
            await ctrl.yield_point()
            bal = bank.read_balance(1)
            await ctrl.yield_point()
            bank.write_balance(1, bal + 10)
        return branch

    if racy:
        # concurrent siblings, read-modify-write -> Lapse lost-update; interleave -> real harm
        trace.events.append(_event("d0", "deposit", 1, (Op.READ, Op.WRITE)))
        trace.events.append(_event("d1", "deposit", 1, (Op.READ, Op.WRITE)))
        schedule = [0, 1, 0, 1]
    else:
        # serialized via a happens-before edge (a lock imposes ordering) -> not concurrent
        trace.events.append(_event("d0", "deposit", 1, (Op.READ, Op.WRITE)))
        trace.events.append(_event("d1", "deposit", 1, (Op.READ, Op.WRITE), parent="d0"))
        schedule = [0, 0, 1, 1]
    return [make(0), make(1)], ops_for_oracle, schedule, False


def _double_charge(bank: Bank, trace: Trace, spec: SimSpec):
    bank.create_account(1, 100)
    racy = spec.variant == "racy"
    # the intended business effect is a single +10 under txn "t"
    ops_for_oracle = [(1, 10, "t", GUARD_NONE), (1, 10, "t", GUARD_NONE)]  # second is the retry of the same txn

    def make_charge(branch_id: int):
        async def branch(ctrl: Controller):
            await ctrl.yield_point()
            if racy:
                bank.atomic_add(1, 10)                       # no idempotency -> applies twice
            else:
                if bank.ledger_insert_if_absent("t", 1, 10): # dedup on the shared txn id
                    bank.atomic_add(1, 10)
        return branch

    if racy:
        trace.events.append(_event("orig", "charge", 1, (Op.WRITE,)))
        trace.events.append(_event("retry", "charge", 1, (Op.WRITE,), retry_of="orig"))
    else:
        trace.events.append(_event("orig", "charge", 1, (Op.WRITE,), idem="t"))
        trace.events.append(_event("retry", "charge", 1, (Op.WRITE,), retry_of="orig", idem="t"))
    return [make_charge(0), make_charge(1)], ops_for_oracle, [0, 1], False


def _transfer(bank: Bank, trace: Trace, spec: SimSpec):
    bank.create_account(1, 100)
    bank.create_account(2, 100)
    racy = spec.variant == "racy"
    # two transfers, both moving 10 out of account 1 (shared source -> contention)
    ops_for_oracle = [(1, -10, "x0", GUARD_NONE), (2, 10, "x0", GUARD_NONE),
                      (1, -10, "x1", GUARD_NONE), (2, 10, "x1", GUARD_NONE)]

    def make(branch_id: int):
        async def branch(ctrl: Controller):
            await ctrl.yield_point()
            bal = bank.read_balance(1)
            await ctrl.yield_point()
            bank.write_balance(1, bal - 10)
            bank.atomic_add(2, 10)
        return branch

    if racy:
        trace.events.append(_event("x0", "transfer", 1, (Op.READ, Op.WRITE)))
        trace.events.append(_event("x1", "transfer", 1, (Op.READ, Op.WRITE)))
        schedule = [0, 1, 0, 1]
    else:
        trace.events.append(_event("x0", "transfer", 1, (Op.READ, Op.WRITE)))
        trace.events.append(_event("x1", "transfer", 1, (Op.READ, Op.WRITE), parent="x0"))
        schedule = [0, 0, 1, 1]
    # conservation: account 2 always credited via atomic_add; harm shows as account 1 too high
    return [make(0), make(1)], ops_for_oracle, schedule, False


def _overdraft(bank: Bank, trace: Trace, spec: SimSpec):
    bank.create_account(1, 100)
    racy = spec.variant == "racy"
    ops_for_oracle = [(1, -80, "w0", GUARD_NON_NEGATIVE), (1, -80, "w1", GUARD_NON_NEGATIVE)]

    def make(branch_id: int):
        async def branch(ctrl: Controller):
            await ctrl.yield_point()
            bal = bank.read_balance(1)            # check against a (possibly stale) balance
            await ctrl.yield_point()
            if bal >= 80:
                bank.atomic_add(1, -80)           # deduct cumulatively -> stale check -> overdraft
        return branch

    if racy:
        trace.events.append(_event("w0", "withdraw", 1, (Op.READ, Op.WRITE)))
        trace.events.append(_event("w1", "withdraw", 1, (Op.READ, Op.WRITE)))
        schedule = [0, 1, 0, 1]
    else:
        trace.events.append(_event("w0", "withdraw", 1, (Op.READ, Op.WRITE)))
        trace.events.append(_event("w1", "withdraw", 1, (Op.READ, Op.WRITE), parent="w0"))
        schedule = [0, 0, 1, 1]
    return [make(0), make(1)], ops_for_oracle, schedule, False


_PATTERNS = {
    "lost_update": _lost_update,
    "double_charge": _double_charge,
    "transfer": _transfer,
    "overdraft": _overdraft,
}


def run_sim(spec: SimSpec) -> SimResult:
    if spec.pattern not in _PATTERNS:
        raise ValueError(f"unknown pattern {spec.pattern!r}")
    bank = Bank()
    trace = Trace()
    branches, ops_for_oracle, schedule, allow_negative = _PATTERNS[spec.pattern](bank, trace, spec)
    initial = bank.balances()

    ctrl = Controller(seed=spec.seed, n_branches=len(branches), schedule=schedule)
    thunks = [(lambda b=b: b(ctrl)) for b in branches]
    asyncio.run(ctrl.run(thunks))

    observed = bank.balances()
    expected = expected_serial_balances(initial, ops_for_oracle)
    oracle = check(observed, expected, allow_negative=allow_negative)
    races = detect(trace)
    label = Label.RACY if spec.variant == "racy" else Label.SAFE
    return SimResult(spec=spec, label=label, trace=trace, races=races,
                     observed=observed, expected=expected, oracle=oracle)
