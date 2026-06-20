from __future__ import annotations

from evaluation.scenario import Label
from evaluation.sim.scenario_sim import SimSpec, run_sim


def test_racy_lost_update_flagged_and_harmful():
    res = run_sim(SimSpec(id="lu-racy", pattern="lost_update", variant="racy"))
    assert res.label is Label.RACY
    assert res.races, "Lapse must flag the racy lost-update"
    assert res.oracle.harm, "the forced interleaving must lose an update (real harm)"


def test_safe_lost_update_clean():
    res = run_sim(SimSpec(id="lu-safe", pattern="lost_update", variant="safe"))
    assert res.label is Label.SAFE
    assert res.races == []
    assert res.oracle.harm is False


def test_racy_double_charge_flagged_and_harmful():
    res = run_sim(SimSpec(id="dc-racy", pattern="double_charge", variant="racy"))
    assert res.races and res.oracle.harm  # retry double-applies


def test_safe_double_charge_clean():
    res = run_sim(SimSpec(id="dc-safe", pattern="double_charge", variant="safe"))
    assert res.races == [] and res.oracle.harm is False  # idempotency key dedups


def test_racy_overdraft_negative_and_flagged():
    res = run_sim(SimSpec(id="od-racy", pattern="overdraft", variant="racy"))
    assert res.races and res.oracle.harm
    assert any(b < 0 for b in res.observed.values())


def test_as_scenario_result_view():
    sr = run_sim(SimSpec(id="lu-racy", pattern="lost_update", variant="racy")).as_scenario_result()
    assert sr.tier == "sim" and sr.backend == "bank" and sr.ground_truth.label is Label.RACY


def test_safe_transfer_is_clean():
    res = run_sim(SimSpec(id="tr-safe", pattern="transfer", variant="safe"))
    assert res.label is Label.SAFE
    assert res.races == []
    assert res.oracle.harm is False


def test_racy_transfer_flagged_and_harmful():
    res = run_sim(SimSpec(id="tr-racy", pattern="transfer", variant="racy"))
    assert res.races and res.oracle.harm
