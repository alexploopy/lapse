from __future__ import annotations

from evaluation.scenario import GroundTruth, Label, ScenarioResult
from evaluation.scorer import predicted_label, score_objective
from lapse.model import Anomaly, Race, Severity, Confidence, Trace


def _race():
    return Race(Anomaly.WRITE_WRITE, "sql:acct", "a0", "a1", Confidence.OBSERVED, Severity.HIGH)


def _result(rid, backend, label, anomaly, races):
    return ScenarioResult(rid, "curated", backend,
                          GroundTruth(label, anomaly), Trace(), races)


def test_predicted_label():
    assert predicted_label(_result("x", "sqlite", Label.RACY, Anomaly.WRITE_WRITE, [_race()])) is Label.RACY
    assert predicted_label(_result("y", "sqlite", Label.SAFE, None, [])) is Label.SAFE


def test_perfect_classifier_scores_one():
    results = [
        _result("tp", "sqlite", Label.RACY, Anomaly.WRITE_WRITE, [_race()]),
        _result("tn", "http", Label.SAFE, None, []),
    ]
    s = score_objective(results)
    assert s.precision == 1.0 and s.recall == 1.0 and s.f1 == 1.0
    assert s.fp == 0 and s.fn == 0


def test_false_positive_and_negative_counted():
    results = [
        _result("fp", "http", Label.SAFE, None, [_race()]),          # safe but flagged
        _result("fn", "file", Label.RACY, Anomaly.WRITE_WRITE, []),  # racy but missed
    ]
    s = score_objective(results)
    assert s.fp == 1 and s.fn == 1
    assert "http" in s.by_backend and "file" in s.by_backend


def test_unknown_labels_excluded():
    results = [
        _result("u", "tau2", Label.UNKNOWN, None, [_race()]),
        _result("tn", "http", Label.SAFE, None, []),
    ]
    s = score_objective(results)
    assert s.support == 1  # only the SAFE case counts
