from __future__ import annotations

from evaluation.sim.scenario_sim import SimSpec

_PATTERNS = ("lost_update", "double_charge", "transfer", "overdraft")


def sim_specs() -> list[SimSpec]:
    specs: list[SimSpec] = []
    for pattern in _PATTERNS:
        for variant in ("racy", "safe"):
            specs.append(SimSpec(id=f"{pattern}-{variant}", pattern=pattern, variant=variant))
    return specs
