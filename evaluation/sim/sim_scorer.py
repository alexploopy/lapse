from __future__ import annotations

from dataclasses import dataclass, field

from evaluation.scenario import Label
from evaluation.sim.scenario_sim import SimResult


@dataclass
class SimScore:
    n: int
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float
    recall: float
    f1: float
    oracle_harm_runs: int
    missed_harm: int               # oracle.harm AND Lapse flagged nothing — must be 0
    by_pattern: dict = field(default_factory=dict)


def _prf(tp: int, fp: int, fn: int) -> tuple:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return precision, recall, f1


def score_sim(results: list) -> SimScore:
    tp = fp = fn = tn = harm_runs = missed = 0
    by_pattern: dict = {}
    for r in results:
        flagged = bool(r.races)
        racy = r.label is Label.RACY
        if racy and flagged:
            tp += 1
        elif racy and not flagged:
            fn += 1
        elif not racy and flagged:
            fp += 1
        else:
            tn += 1
        if r.oracle.harm:
            harm_runs += 1
            if not flagged:
                missed += 1  # real harm occurred and Lapse said nothing
        bucket = by_pattern.setdefault(r.spec.pattern, {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
        key = "tp" if (racy and flagged) else "fn" if racy else "fp" if flagged else "tn"
        bucket[key] += 1
    precision, recall, f1 = _prf(tp, fp, fn)
    return SimScore(n=len(results), tp=tp, fp=fp, fn=fn, tn=tn,
                    precision=precision, recall=recall, f1=f1,
                    oracle_harm_runs=harm_runs, missed_harm=missed, by_pattern=by_pattern)
