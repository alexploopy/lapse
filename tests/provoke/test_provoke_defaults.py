from __future__ import annotations

from lapse.provoke import DEFAULT_SEEDS
from lapse.provoke.scheduler import (
    DEFAULT_MAX_STEPS,
    DEFAULT_N_BRANCHES,
    DEFAULT_PCT_DEPTH,
    Controller,
)


def test_default_values_unchanged():
    assert DEFAULT_SEEDS == 50
    assert DEFAULT_N_BRANCHES == 2
    assert DEFAULT_MAX_STEPS == 8
    assert DEFAULT_PCT_DEPTH == 2


def test_controller_uses_default_constants():
    ctrl = Controller(seed=0)
    assert ctrl.depth == DEFAULT_PCT_DEPTH
    assert len(ctrl._priorities) == DEFAULT_N_BRANCHES
