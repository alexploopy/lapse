from __future__ import annotations

from lapse.model import Event, Trace, Op, ResourceAccess, Anomaly
from lapse.detect import detect


def _ev(id, accesses, parent_id="turn", retry_of=None, idem=None):
    return Event(
        id=id,
        tool_name="tool",
        parent_id=parent_id,
        retry_of=retry_of,
        idempotency_key=idem,
        accesses=tuple(ResourceAccess(r, op, "test") for r, op in accesses),
    )


def test_concurrent_double_write_is_write_write():
    a = _ev("a", [("db://o/1", Op.WRITE)])
    b = _ev("b", [("db://o/1", Op.WRITE)])
    races = detect(Trace(events=[a, b]))
    assert len(races) == 1
    assert races[0].anomaly is Anomaly.WRITE_WRITE
    assert races[0].resource_id == "db://o/1"


def test_concurrent_read_modify_write_is_lost_update():
    a = _ev("a", [("db://acct/1", Op.READ), ("db://acct/1", Op.WRITE)])
    b = _ev("b", [("db://acct/1", Op.READ), ("db://acct/1", Op.WRITE)])
    races = detect(Trace(events=[a, b]))
    assert len(races) == 1
    assert races[0].anomaly is Anomaly.LOST_UPDATE


def test_ordered_writes_are_not_a_race():
    a = _ev("a", [("db://o/1", Op.WRITE)], parent_id="turn")
    c = _ev("c", [("db://o/1", Op.WRITE)], parent_id="a")  # c happens-after a
    assert detect(Trace(events=[a, c])) == []


def test_different_resources_are_not_a_race():
    a = _ev("a", [("db://o/1", Op.WRITE)])
    b = _ev("b", [("db://o/2", Op.WRITE)])
    assert detect(Trace(events=[a, b])) == []


def test_read_only_concurrency_is_not_a_race():
    a = _ev("a", [("db://o/1", Op.READ)])
    b = _ev("b", [("db://o/1", Op.READ)])
    assert detect(Trace(events=[a, b])) == []


def test_shared_idempotency_key_suppresses_race():
    a = _ev("a", [("db://o/1", Op.WRITE)], idem="k1")
    b = _ev("b", [("db://o/1", Op.WRITE)], idem="k1")
    assert detect(Trace(events=[a, b])) == []


def test_non_idempotent_retry_is_flagged():
    orig = _ev("o1", [("stripe://charges/c1", Op.WRITE)], parent_id="turn")
    retry = _ev("r1", [("stripe://charges/c1", Op.WRITE)], parent_id="turn", retry_of="o1")
    races = detect(Trace(events=[orig, retry]))
    assert len(races) == 1  # retry/original pair must NOT also be flagged WRITE_WRITE
    assert any(r.anomaly is Anomaly.NON_IDEMPOTENT_RETRY for r in races)
    flagged = next(r for r in races if r.anomaly is Anomaly.NON_IDEMPOTENT_RETRY)
    assert (flagged.event_a_id, flagged.event_b_id) == ("o1", "r1")
    assert flagged.resource_id == "stripe://charges/c1"


def test_retry_with_idempotency_key_is_safe():
    orig = _ev("o1", [("stripe://charges/c1", Op.WRITE)], idem="k1")
    retry = _ev("r1", [("stripe://charges/c1", Op.WRITE)], retry_of="o1", idem="k1")
    races = detect(Trace(events=[orig, retry]))
    assert not any(r.anomaly is Anomaly.NON_IDEMPOTENT_RETRY for r in races)


def test_retry_of_missing_target_is_safe():
    e = _ev("r1", [("db://o/1", Op.WRITE)], retry_of="ghost")
    assert detect(Trace(events=[e])) == []
