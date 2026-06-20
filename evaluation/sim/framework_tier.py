from __future__ import annotations

from dataclasses import dataclass

from lapse.detect import detect
from evaluation.scenario import GroundTruth, Label, ScenarioResult
from evaluation.sim.bank import Bank
from evaluation.sim.oracle import GUARD_NONE, OracleVerdict, check, expected_serial_balances
from evaluation.sim.record_replay import load_cassette, replay
from lapse.resolve import resolve_trace

# Each committed cassette + its by-construction label and the accounts it touches.
_CASSETTES = {
    "racy": {"label": Label.RACY, "accounts": {1: 100},
             "ops": [(1, 10, "c1", GUARD_NONE), (1, 20, "c2", GUARD_NONE)]},
    "safe": {"label": Label.SAFE, "accounts": {1: 100, 2: 100},
             "ops": [(1, 10, "c1", GUARD_NONE), (2, 20, "c2", GUARD_NONE)]},
}


@dataclass
class FrameworkResult:
    name: str
    label: Label
    trace: object
    races: list
    oracle: OracleVerdict

    def as_scenario_result(self) -> ScenarioResult:
        return ScenarioResult(scenario_id=f"framework-{self.name}", tier="sim",
                              backend="langgraph", ground_truth=GroundTruth(self.label),
                              trace=self.trace, races=self.races)


def run_framework_cassettes() -> list:
    results = []
    for name, meta in _CASSETTES.items():
        bank = Bank()
        for acct, bal in meta["accounts"].items():
            bank.create_account(acct, bal)
        record = load_cassette(name)
        trace = replay(record, bank)
        resolve_trace(trace)
        races = detect(trace)
        observed = bank.balances()
        expected = expected_serial_balances(meta["accounts"], meta["ops"])
        oracle = check(observed, expected)
        results.append(FrameworkResult(name, meta["label"], trace, races, oracle))
    return results
