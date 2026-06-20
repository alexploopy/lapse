from __future__ import annotations

from evaluation.scenario import Label
from evaluation.sim.oracle import OracleVerdict
from evaluation.sim.scenario_sim import SimResult, SimSpec
from evaluation.sim.sim_scorer import score_sim
from lapse.model import Anomaly, Confidence, Race, Severity, Trace


def _race():
    return Race(Anomaly.LOST_UPDATE, "sql:accounts/1", "d0", "d1", Confidence.OBSERVED, Severity.HIGH)


def _res(rid, pattern, variant, races, harm):
    label = Label.RACY if variant == "racy" else Label.SAFE
    return SimResult(SimSpec(rid, pattern, variant), label, Trace(), races,
                     observed={}, expected={}, oracle=OracleVerdict(harm, ["x"] if harm else []))


def test_perfect_sim_scores_one_and_no_missed_harm():
    results = [
        _res("lu-racy", "lost_update", "racy", [_race()], harm=True),
        _res("lu-safe", "lost_update", "safe", [], harm=False),
    ]
    s = score_sim(results)
    assert s.precision == 1.0 and s.recall == 1.0 and s.f1 == 1.0
    assert s.missed_harm == 0 and s.oracle_harm_runs == 1


def test_missed_harm_is_counted():
    # oracle saw harm but Lapse flagged nothing -> the cardinal sin
    results = [_res("x", "lost_update", "racy", [], harm=True)]
    s = score_sim(results)
    assert s.missed_harm == 1 and s.fn == 1


def test_potential_confidence_counts_as_a_catch():
    pot = Race(Anomaly.WRITE_WRITE, "sql:accounts/1", "d0", "d1", Confidence.POTENTIAL, Severity.HIGH)
    results = [_res("x", "lost_update", "racy", [pot], harm=True)]
    s = score_sim(results)
    assert s.recall == 1.0 and s.missed_harm == 0
