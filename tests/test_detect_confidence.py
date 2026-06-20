from __future__ import annotations

from lapse.detect import detect
from lapse.model import Confidence, Event, Op, ResourceAccess, Trace


def _w(id, t_start=0.0, t_end=0.0):
    return Event(id=id, tool_name="charge", parent_id="turn", t_start=t_start, t_end=t_end,
                 accesses=(ResourceAccess("db://acct/1", Op.WRITE, "test"),))


def test_overlapping_concurrent_writes_are_observed():
    races = detect(Trace(events=[_w("a", 0, 10), _w("b", 5, 15)]))
    assert len(races) == 1
    assert races[0].confidence is Confidence.OBSERVED


def test_disjoint_concurrent_writes_are_potential_not_suppressed():
    races = detect(Trace(events=[_w("a", 0, 2), _w("b", 5, 7)]))
    assert len(races) == 1                       # NOT suppressed — recall preserved
    assert races[0].confidence is Confidence.POTENTIAL


def test_unset_timing_is_observed():
    races = detect(Trace(events=[_w("a"), _w("b")]))
    assert len(races) == 1
    assert races[0].confidence is Confidence.OBSERVED


def test_retry_disjoint_intervals_stays_observed_not_downgraded():
    orig = Event(id="o", tool_name="charge", parent_id="turn", t_start=0.0, t_end=2.0,
                 accesses=(ResourceAccess("db://acct/1", Op.WRITE, "test"),))
    retry = Event(id="r", tool_name="charge", parent_id="turn", t_start=5.0, t_end=7.0,
                  retry_of="o",
                  accesses=(ResourceAccess("db://acct/1", Op.WRITE, "test"),))
    from lapse.model import Anomaly
    races = detect(Trace(events=[orig, retry]))
    retry_race = next(r for r in races if r.anomaly is Anomaly.NON_IDEMPOTENT_RETRY)
    assert retry_race.confidence is Confidence.OBSERVED   # retry double-effect is certain
