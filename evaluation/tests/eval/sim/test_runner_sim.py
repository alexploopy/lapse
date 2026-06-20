from __future__ import annotations

from evaluation.sim.runner_sim import build_sim_scorecard, run_sim_corpus


def test_sim_corpus_is_clean_and_loses_no_harm():
    results = run_sim_corpus()
    assert len(results) == 8                       # 4 patterns x {racy, safe}
    sc = build_sim_scorecard(results)
    # detector agrees with every by-construction label
    assert sc.objective.fp == 0 and sc.objective.fn == 0
    # the cardinal invariant: Lapse never missed a run where the oracle saw real harm
    assert sc.sim["missed_harm"] == 0
    assert sc.sim["oracle_harm_runs"] >= 4         # every racy pattern manifested harm
