from __future__ import annotations

from evaluation.scenario import Label
from evaluation.sim.framework_tier import run_framework_cassettes


def test_replayed_cassettes_score_clean():
    results = run_framework_cassettes()
    names = {r.name for r in results}
    assert {"racy", "safe"} <= names
    for r in results:
        flagged = bool(r.races)
        expect_racy = r.label is Label.RACY
        assert flagged == expect_racy, f"{r.name}: detector disagreed with by-construction label"
        # cardinal invariant: if the oracle saw harm, Lapse must have flagged it
        assert not (r.oracle.harm and not flagged), f"{r.name}: missed real harm"


def test_framework_replay_is_deterministic():
    a = {r.name: (len(r.races), tuple(sorted(r.observed.items())) if hasattr(r, "observed") else None)
         for r in run_framework_cassettes()}
    b = {r.name: (len(r.races), tuple(sorted(r.observed.items())) if hasattr(r, "observed") else None)
         for r in run_framework_cassettes()}
    assert a == b, (a, b)
