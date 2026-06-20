# evaluation/corpus_mutation.py
from __future__ import annotations

import random

from evaluation.scenario import Scenario, ScenarioSpec

_BACKENDS = ("sqlite", "http", "file")
_PATTERNS = ("write_write", "lost_update", "retry")

DEFAULT_N_MUTATION = 200
DEFAULT_SEED = 0


def mutation_scenarios(n: int = DEFAULT_N_MUTATION, seed: int = DEFAULT_SEED) -> list[Scenario]:
    """Deterministically materialize a labeled corpus by mutating the template.

    Each case's label is derived from its parameters (see derive_label), never
    guessed — so the corpus carries hard ground truth.
    """
    rng = random.Random(seed)
    out: list[Scenario] = []
    for i in range(n):
        backend = rng.choice(_BACKENDS)
        pattern = rng.choice(_PATTERNS)
        locked = rng.random() < 0.5
        has_key = rng.random() < 0.5
        spec = ScenarioSpec(
            id=f"mut-{i:04d}",
            backend=backend,
            pattern=pattern,
            locked=locked,
            idempotency_key="mut-key" if has_key else None,
        )
        out.append(Scenario(spec, tier="mutation"))
    return out
