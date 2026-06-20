# tests/provoke/test_scheduler.py
from __future__ import annotations

import asyncio

from lapse.provoke.scheduler import Controller


def _run(ctrl, n_branches, ops_per_branch, log):
    def make(bid):
        async def branch():
            for i in range(ops_per_branch):
                await ctrl.yield_point()
                log.append((bid, i))
        return branch
    asyncio.run(ctrl.run([make(b) for b in range(n_branches)]))


def test_all_ops_execute_exactly_once():
    log: list[tuple[int, int]] = []
    ctrl = Controller(seed=0, n_branches=2, max_steps=8, depth=2)
    _run(ctrl, 2, 2, log)
    # both branches ran both of their ops
    assert sorted(log) == [(0, 0), (0, 1), (1, 0), (1, 1)]
    # the schedule signature has one step per executed op
    assert len(ctrl.record.signature()) == 4


def test_same_seed_reproduces_signature():
    sigs = []
    for _ in range(2):
        log: list = []
        ctrl = Controller(seed=7, n_branches=2, max_steps=8, depth=2)
        _run(ctrl, 2, 2, log)
        sigs.append(ctrl.record.signature())
    assert sigs[0] == sigs[1]


def test_explores_multiple_interleavings_across_seeds():
    seen = set()
    for seed in range(20):
        log: list = []
        ctrl = Controller(seed=seed, n_branches=2, max_steps=8, depth=2)
        _run(ctrl, 2, 2, log)
        seen.add(ctrl.record.signature())
    # the scheduler must actually explore (not always produce the same order)
    assert len(seen) > 1
