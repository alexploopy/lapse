from __future__ import annotations

from lapse.detect import detect
from evaluation.sim.bank import Bank
from evaluation.sim.record_replay import RunRecord, record_from_json, record_to_json, replay
from lapse.resolve import resolve_trace


def test_record_json_roundtrip():
    r = RunRecord(prompt="p", decisions=[[{"name": "deposit", "args": {"account": 1, "amount": 10}, "id": "a"}]])
    assert record_from_json(record_to_json(r)).decisions == r.decisions


def test_replay_reconstructs_concurrent_race_deterministically():
    # two parallel deposits to account 1 in one model step -> concurrent siblings -> race
    rec = RunRecord(prompt="x", decisions=[[
        {"name": "deposit", "args": {"account": 1, "amount": 10}, "id": "c1"},
        {"name": "deposit", "args": {"account": 1, "amount": 20}, "id": "c2"},
    ]])
    bank = Bank(); bank.create_account(1, 100)
    trace = replay(rec, bank)
    resolve_trace(trace)
    races = detect(trace)
    assert len(trace.events) == 2
    assert any(r.resource_id == "tool://deposit/1" for r in races)
    # deterministic: a second replay yields the same race count
    bank2 = Bank(); bank2.create_account(1, 100)
    assert len(detect(_resolved(replay(rec, bank2)))) == len(races)


def _resolved(trace):
    resolve_trace(trace); return trace


def test_replay_distinct_accounts_is_clean():
    rec = RunRecord(prompt="x", decisions=[[
        {"name": "deposit", "args": {"account": 1, "amount": 10}, "id": "c1"},
        {"name": "deposit", "args": {"account": 2, "amount": 20}, "id": "c2"},
    ]])
    bank = Bank(); bank.create_account(1, 100); bank.create_account(2, 100)
    trace = replay(rec, bank)
    resolve_trace(trace)
    assert detect(trace) == []
