from __future__ import annotations

from evaluation.sim.apps.bank_agent import (
    AGENT_RECURSION_LIMIT,
    MAX_CONCURRENCY,
    agent_run_config,
)


def test_constants_unchanged():
    assert AGENT_RECURSION_LIMIT == 8
    assert MAX_CONCURRENCY == 1


def test_run_config_carries_both_limits():
    sentinel = object()
    cfg = agent_run_config(sentinel)
    assert cfg["callbacks"] == [sentinel]
    assert cfg["recursion_limit"] == AGENT_RECURSION_LIMIT
    assert cfg["max_concurrency"] == MAX_CONCURRENCY


def test_replay_path_uses_the_shared_config():
    # the replay module must build its invoke config from the shared builder so it
    # cannot drop max_concurrency the way the old hardcoded dict did
    import inspect

    from evaluation.sim import record_replay

    assert "agent_run_config" in inspect.getsource(record_replay.replay)
