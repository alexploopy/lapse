from __future__ import annotations

from dataclasses import dataclass, field

from sklearn.metrics import precision_recall_fscore_support

from evaluation.scenario import Label, ScenarioResult


def predicted_label(result: ScenarioResult) -> Label:
    return Label.RACY if result.races else Label.SAFE


@dataclass
class ObjectiveScore:
    precision: float
    recall: float
    f1: float
    tp: int
    fp: int
    fn: int
    tn: int
    support: int
    by_backend: dict = field(default_factory=dict)
    by_anomaly: dict = field(default_factory=dict)


def _confusion(pairs: list[tuple[Label, Label]]) -> tuple[int, int, int, int]:
    tp = sum(1 for t, p in pairs if t is Label.RACY and p is Label.RACY)
    fp = sum(1 for t, p in pairs if t is Label.SAFE and p is Label.RACY)
    fn = sum(1 for t, p in pairs if t is Label.RACY and p is Label.SAFE)
    tn = sum(1 for t, p in pairs if t is Label.SAFE and p is Label.SAFE)
    return tp, fp, fn, tn


def _prf(pairs: list[tuple[Label, Label]]) -> tuple[float, float, float]:
    if not pairs:
        return 0.0, 0.0, 0.0
    y_true = [1 if t is Label.RACY else 0 for t, _ in pairs]
    y_pred = [1 if p is Label.RACY else 0 for _, p in pairs]
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", pos_label=1, zero_division=0
    )
    return float(precision), float(recall), float(f1)


def score_objective(results: list[ScenarioResult]) -> ObjectiveScore:
    # Exclude UNKNOWN-labeled results (no hard ground truth).
    labeled = [r for r in results if r.ground_truth.label is not Label.UNKNOWN]
    pairs = [(r.ground_truth.label, predicted_label(r)) for r in labeled]
    precision, recall, f1 = _prf(pairs)
    tp, fp, fn, tn = _confusion(pairs)

    by_backend: dict = {}
    for backend in sorted({r.backend for r in labeled}):
        sub = [(r.ground_truth.label, predicted_label(r)) for r in labeled if r.backend == backend]
        p, rc, fone = _prf(sub)
        t, f, n, tnn = _confusion(sub)
        by_backend[backend] = {"precision": p, "recall": rc, "f1": fone,
                               "tp": t, "fp": f, "fn": n, "tn": tnn}

    by_anomaly: dict = {}
    racy = [r for r in labeled if r.ground_truth.label is Label.RACY and r.ground_truth.anomaly]
    for anomaly in sorted({r.ground_truth.anomaly.value for r in racy}):
        sub = [r for r in racy if r.ground_truth.anomaly.value == anomaly]
        # typed recall: detector must flag the EXPECTED anomaly type on these cases
        hit = sum(1 for r in sub if any(x.anomaly is r.ground_truth.anomaly for x in r.races))
        by_anomaly[anomaly] = {"recall": (hit / len(sub) if sub else 0.0),
                               "hits": hit, "support": len(sub)}

    return ObjectiveScore(
        precision=precision, recall=recall, f1=f1,
        tp=tp, fp=fp, fn=fn, tn=tn, support=len(pairs),
        by_backend=by_backend, by_anomaly=by_anomaly,
    )
