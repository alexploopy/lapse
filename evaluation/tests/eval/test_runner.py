from __future__ import annotations

from evaluation.runner import below_threshold, build_scorecard, run_tier


def test_run_curated_then_score_is_clean():
    results = run_tier("curated")
    sc = build_scorecard(results)            # judge=None -> objective only
    assert sc.objective.support > 0
    assert sc.objective.fp == 0 and sc.objective.fn == 0   # detector agrees with corpus
    assert sc.actionability is None


def test_threshold_gate():
    results = run_tier("curated")
    sc = build_scorecard(results)
    assert below_threshold(sc, min_f1=1.01) is True        # impossible bar -> gate trips
    assert below_threshold(sc, min_f1=0.5) is False
