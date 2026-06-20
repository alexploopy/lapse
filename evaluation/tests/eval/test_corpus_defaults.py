from __future__ import annotations

from evaluation.corpus_mutation import DEFAULT_N_MUTATION, DEFAULT_SEED, mutation_scenarios


def test_default_values_unchanged():
    assert DEFAULT_N_MUTATION == 200
    assert DEFAULT_SEED == 0


def test_mutation_scenarios_default_count():
    assert len(mutation_scenarios()) == DEFAULT_N_MUTATION
