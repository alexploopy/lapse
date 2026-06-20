from __future__ import annotations

import re

from .hb import HappensBefore, intervals_overlap_or_unknown
from .model import (
    Anomaly,
    Confidence,
    Event,
    Op,
    PROVENANCE_DECLARED,
    PROVENANCE_FILE,
    PROVENANCE_HTTP,
    PROVENANCE_SQL,
    Race,
    Severity,
    Trace,
)
from .serialgraph import detect_write_skew


def _writes(e: Event, resource_id: str) -> bool:
    return any(a.resource_id == resource_id and a.op is Op.WRITE for a in e.accesses)


def _reads(e: Event, resource_id: str) -> bool:
    return any(a.resource_id == resource_id and a.op is Op.READ for a in e.accesses)


def _rmw(e: Event, resource_id: str) -> bool:
    return _reads(e, resource_id) and _writes(e, resource_id)


def _resources(e: Event) -> set[str]:
    return {a.resource_id for a in e.accesses}


def _shares_idempotency_key(a: Event, b: Event) -> bool:
    return a.idempotency_key is not None and a.idempotency_key == b.idempotency_key


def _commutative(e: Event, resource_id: str) -> bool:
    return any(a.resource_id == resource_id and a.commutative for a in e.accesses)


_STRONG_PROVENANCE = frozenset({PROVENANCE_DECLARED, PROVENANCE_HTTP, PROVENANCE_SQL, PROVENANCE_FILE})
_MONEY_NAME_HINTS = (
    "charge", "refund", "payout", "capture", "pay", "payment", "invoice",
    "transfer", "withdraw", "deposit", "checkout", "billing", "settle",
)


def _provenance_on(e: Event, resource_id: str) -> str | None:
    for a in e.accesses:
        if a.resource_id == resource_id:
            return a.provenance
    return None


def _is_money_move(e: Event) -> bool:
    lname = e.tool_name.lower()
    tokens = set(re.split(r"[^a-z0-9]+", lname))
    return any(lname.startswith(h) or h in tokens for h in _MONEY_NAME_HINTS)


def _severity_for(anomaly: Anomaly, a: Event, b: Event, resource_id: str) -> Severity:
    """HIGH for retries/lost-updates; for a plain write-write, HIGH when it rests on
    a strong (declared/parsed) signal or a money-moving tool name, else MEDIUM."""
    if anomaly in (Anomaly.NON_IDEMPOTENT_RETRY, Anomaly.LOST_UPDATE):
        return Severity.HIGH
    pa, pb = _provenance_on(a, resource_id), _provenance_on(b, resource_id)
    if pa in _STRONG_PROVENANCE or pb in _STRONG_PROVENANCE:
        return Severity.HIGH
    if _is_money_move(a) or _is_money_move(b):
        return Severity.HIGH
    return Severity.MEDIUM


def detect(trace: Trace, confidence: Confidence = Confidence.OBSERVED) -> list[Race]:
    hb = HappensBefore(trace)
    events = trace.events
    races: list[Race] = []

    for i in range(len(events)):
        for j in range(i + 1, len(events)):
            a, b = events[i], events[j]
            # A retry and its original are classified by the retry rule below,
            # not as a concurrent write-write — skip them here to avoid double-flagging.
            if a.retry_of == b.id or b.retry_of == a.id:
                continue
            if not hb.concurrent(a.id, b.id):
                continue
            for r in sorted(_resources(a) & _resources(b)):
                # High precision: require BOTH events to write the shared resource.
                if not (_writes(a, r) and _writes(b, r)):
                    continue
                if _shares_idempotency_key(a, b):
                    continue
                if _commutative(a, r) and _commutative(b, r):
                    continue  # order-independent effect on this resource — not a race
                anomaly = (
                    Anomaly.LOST_UPDATE
                    if (_rmw(a, r) and _rmw(b, r))
                    else Anomaly.WRITE_WRITE
                )
                race_conf = confidence
                if confidence is Confidence.OBSERVED and not intervals_overlap_or_unknown(a, b):
                    # HB-concurrent but they did not overlap in this observed run:
                    # a real latent race that didn't manifest this time.
                    race_conf = Confidence.POTENTIAL
                races.append(Race(anomaly, r, a.id, b.id, race_conf,
                                  _severity_for(anomaly, a, b, r)))

    by_id = trace.by_id()
    for e in events:
        if e.retry_of is None:
            continue
        orig = by_id.get(e.retry_of)
        if orig is None:
            continue
        if _shares_idempotency_key(e, orig):
            continue
        for r in sorted(_resources(e) & _resources(orig)):
            if _writes(e, r) and _writes(orig, r):
                races.append(Race(
                    Anomaly.NON_IDEMPOTENT_RETRY, r, orig.id, e.id, confidence,
                    _severity_for(Anomaly.NON_IDEMPOTENT_RETRY, orig, e, r),
                ))

    # Write-skew keeps the base confidence (no temporal-overlap downgrade): it is a
    # structural multi-resource anomaly, not a single-resource timing race.
    races.extend(detect_write_skew(trace, confidence))
    return races
