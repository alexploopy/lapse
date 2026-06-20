# evaluation/tests/eval/test_corpus_mutation.py
from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from evaluation.corpus_mutation import mutation_scenarios
from evaluation.scenario import Label, Scenario, ScenarioSpec


def test_generator_is_deterministic_and_sized():
    a = [s.id for s in mutation_scenarios(n=50, seed=7)]
    b = [s.id for s in mutation_scenarios(n=50, seed=7)]
    assert a == b and len(a) == 50


def test_generator_contains_both_labels():
    labels = {s.ground_truth().label for s in mutation_scenarios(n=100, seed=1)}
    assert Label.RACY in labels and Label.SAFE in labels


@settings(max_examples=150, deadline=None)
@given(
    backend=st.sampled_from(["sqlite", "http", "file"]),
    pattern=st.sampled_from(["write_write", "lost_update", "retry"]),
    locked=st.booleans(),
    has_key=st.booleans(),
)
def test_detector_matches_derived_label_for_all_mutations(backend, pattern, locked, has_key):
    spec = ScenarioSpec(
        id="prop", backend=backend, pattern=pattern, locked=locked,
        idempotency_key="k" if has_key else None,
    )
    res = Scenario(spec, tier="mutation").run()
    predicted_racy = bool(res.races)
    expected_racy = res.ground_truth.label is Label.RACY
    assert predicted_racy == expected_racy
