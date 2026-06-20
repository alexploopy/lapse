from __future__ import annotations

import pytest

from lapse.cassette import Cassette, CassetteMiss


def test_record_then_replay_fifo():
    c = Cassette()
    c.record("charge", {"id": "c1"}, {"ok": True, "n": 1})
    c.record("charge", {"id": "c1"}, {"ok": True, "n": 2})
    c.record("balance", {"id": "c1"}, 100)
    assert c.replay("charge", {"id": "c1"}) == {"ok": True, "n": 1}
    assert c.replay("charge", {"id": "c1"}) == {"ok": True, "n": 2}  # FIFO order
    assert c.replay("balance", {"id": "c1"}) == 100


def test_arg_order_does_not_matter():
    c = Cassette()
    c.record("t", {"a": 1, "b": 2}, "r")
    assert c.replay("t", {"b": 2, "a": 1}) == "r"  # canonical (sorted) key


def test_miss_raises():
    c = Cassette()
    with pytest.raises(CassetteMiss):
        c.replay("nope", {})


def test_json_round_trip_preserves_replay():
    c = Cassette()
    c.record("charge", {"id": "c1"}, {"ok": True})
    restored = Cassette.from_json(c.to_json())
    assert restored.replay("charge", {"id": "c1"}) == {"ok": True}
