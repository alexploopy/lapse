from __future__ import annotations

from evaluation.sim.corpus_sim import sim_specs


def test_corpus_has_racy_and_safe_per_pattern():
    specs = sim_specs()
    patterns = {s.pattern for s in specs}
    assert patterns == {"lost_update", "double_charge", "transfer", "overdraft"}
    for p in patterns:
        variants = {s.variant for s in specs if s.pattern == p}
        assert variants == {"racy", "safe"}, p


def test_ids_unique():
    specs = sim_specs()
    assert len({s.id for s in specs}) == len(specs)
