from __future__ import annotations

from evaluation.corpus_curated import curated_scenarios
from evaluation.scenario import Label


def test_corpus_has_matched_pairs_across_backends():
    scs = curated_scenarios()
    backends = {s.backend for s in scs}
    assert {"sqlite", "http", "file"} <= backends
    labels = {s.ground_truth().label for s in scs}
    assert Label.RACY in labels and Label.SAFE in labels


def test_detector_agrees_with_every_curated_label():
    # The curated corpus must be self-consistent: the detector classifies each
    # case the way its construction labels it (this is the FP/FN baseline = 0 errors).
    for s in curated_scenarios():
        res = s.run()
        predicted_racy = bool(res.races)
        expected_racy = res.ground_truth.label is Label.RACY
        assert predicted_racy == expected_racy, f"{s.id}: detector disagreed with label"
