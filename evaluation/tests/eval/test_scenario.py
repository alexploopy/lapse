from __future__ import annotations

from evaluation.scenario import (
    Label, Scenario, ScenarioSpec, build_trace, derive_label,
)
from lapse.model import Anomaly


def test_racy_write_write_sqlite_is_detected():
    s = Scenario(ScenarioSpec(id="ww-sqlite", backend="sqlite", pattern="write_write"))
    res = s.run()
    assert res.ground_truth.label is Label.RACY
    assert res.ground_truth.anomaly is Anomaly.WRITE_WRITE
    assert any(r.anomaly is Anomaly.WRITE_WRITE for r in res.races)


def test_locked_variant_is_safe_via_happens_before():
    s = Scenario(ScenarioSpec(id="ww-locked", backend="sqlite", pattern="write_write", locked=True))
    res = s.run()
    assert res.ground_truth.label is Label.SAFE
    assert res.races == []
    # locked actors are causally ordered (HB edge), not merely time-disjoint
    assert res.trace.events[1].parent_id == res.trace.events[0].id


def test_shared_idempotency_key_is_safe():
    s = Scenario(ScenarioSpec(id="retry-idem", backend="http", pattern="retry",
                              idempotency_key="k1"))
    res = s.run()
    assert res.ground_truth.label is Label.SAFE
    assert res.races == []


def test_derive_label_lost_update():
    gt = derive_label(ScenarioSpec(id="lu", backend="file", pattern="lost_update"))
    assert gt.label is Label.RACY and gt.anomaly is Anomaly.LOST_UPDATE


def test_locked_retry_is_still_racy_without_idempotency_key():
    gt = derive_label(ScenarioSpec(id="lr", backend="http", pattern="retry", locked=True))
    assert gt.label is Label.RACY and gt.anomaly is Anomaly.NON_IDEMPOTENT_RETRY
    gt_safe = derive_label(ScenarioSpec(id="lrk", backend="http", pattern="retry",
                                        locked=True, idempotency_key="k"))
    assert gt_safe.label is Label.SAFE


def test_build_trace_routes_through_backend_resolver():
    # an unlocked sqlite write_write trace resolves to a sql: resource on both events
    trace = build_trace(ScenarioSpec(id="x", backend="sqlite", pattern="write_write"))
    from lapse.resolve import resolve_trace
    resolve_trace(trace)
    resources = {a.resource_id for e in trace.events for a in e.accesses}
    assert any(r.startswith("sql:") for r in resources)
