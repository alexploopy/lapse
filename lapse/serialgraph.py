from __future__ import annotations

from dataclasses import dataclass, field

from lapse.hb import HappensBefore
from lapse.model import Anomaly, Confidence, Op, Race, Severity, Trace


@dataclass
class Transaction:
    agent_id: str
    reads: set[str] = field(default_factory=set)
    writes: set[str] = field(default_factory=set)
    event_ids: list[str] = field(default_factory=list)


def transactions_of(trace: Trace) -> list[Transaction]:
    """Group a trace's events into one transaction per agent_id."""
    by_agent: dict[str, Transaction] = {}
    for e in trace.events:
        txn = by_agent.setdefault(e.agent_id, Transaction(agent_id=e.agent_id))
        txn.event_ids.append(e.id)
        for a in e.accesses:
            (txn.reads if a.op is Op.READ else txn.writes).add(a.resource_id)
    return list(by_agent.values())


def _concurrent(hb: HappensBefore, t1: Transaction, t2: Transaction) -> bool:
    return any(hb.concurrent(e1, e2) for e1 in t1.event_ids for e2 in t2.event_ids)


def detect_write_skew(trace: Trace, confidence: Confidence = Confidence.OBSERVED) -> list[Race]:
    """Flag write-skew: concurrent transactions with mutual read-write
    anti-dependencies on disjoint write-sets (the SSI dangerous structure).

    Limitation: groups by agent_id, so only fires when a trace has >=2 distinct
    transaction identities (e.g. per-branch agent_id from provoke, or multi-agent
    captures). A single-agent trace yields one transaction and no write-skew.
    """
    hb = HappensBefore(trace)
    txns = transactions_of(trace)
    races: list[Race] = []
    for i in range(len(txns)):
        for j in range(i + 1, len(txns)):
            t1, t2 = txns[i], txns[j]
            if t1.writes & t2.writes:
                continue  # same-resource conflict => lost-update/write-write, not skew
            if (t1.reads & t2.writes) and (t2.reads & t1.writes) and _concurrent(hb, t1, t2):
                resource = sorted((t1.reads & t2.writes) | (t2.reads & t1.writes))[0]
                races.append(
                    Race(Anomaly.WRITE_SKEW, resource, t1.event_ids[0], t2.event_ids[0],
                         confidence, Severity.HIGH)
                )
    return races
