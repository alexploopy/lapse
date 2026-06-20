from __future__ import annotations

import enum
from dataclasses import dataclass, field

from lapse.detect import detect
from lapse.model import Anomaly, Event, Op, PROVENANCE_TEST, ResourceAccess, Trace
from lapse.resolve import resolve_trace


class Label(str, enum.Enum):
    RACY = "racy"
    SAFE = "safe"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class GroundTruth:
    label: Label
    anomaly: Anomaly | None = None
    resource_id: str | None = None


@dataclass
class ScenarioResult:
    scenario_id: str
    tier: str
    backend: str
    ground_truth: GroundTruth
    trace: Trace
    races: list  # list[lapse.model.Race]


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    backend: str                       # "sqlite" | "http" | "file"
    pattern: str                       # "write_write" | "lost_update" | "retry"
    n_actors: int = 2
    locked: bool = False               # safe: serialize via disjoint intervals
    idempotency_key: str | None = None # safe: shared key suppresses the race
    resource_key: str = "1"


_PATTERN_ANOMALY = {
    "write_write": Anomaly.WRITE_WRITE,
    "lost_update": Anomaly.LOST_UPDATE,
    "retry": Anomaly.NON_IDEMPOTENT_RETRY,
}


def expected_anomaly(spec: ScenarioSpec) -> Anomaly:
    return _PATTERN_ANOMALY[spec.pattern]


def derive_label(spec: ScenarioSpec) -> GroundTruth:
    """Label is derived from construction parameters, never guessed."""
    if spec.pattern == "retry":
        # A lock does NOT make a non-idempotent retry safe — the retry re-issues
        # the write regardless of locking. Only a shared idempotency key does.
        safe = spec.idempotency_key is not None
    else:
        safe = spec.locked or spec.idempotency_key is not None or spec.n_actors < 2
    if safe:
        return GroundTruth(Label.SAFE)
    return GroundTruth(Label.RACY, anomaly=expected_anomaly(spec),
                       resource_id=_resource_id(spec))


def _resource_id(spec: ScenarioSpec) -> str:
    if spec.backend == "sqlite":
        return "sql:acct"
    if spec.backend == "http":
        return f"http:/acct/{spec.resource_key}"
    return f"file:///data/acct/{spec.resource_key}"


def _backend_args(spec: ScenarioSpec, op: Op) -> dict:
    """Args shaped so the real resolver adapters classify them correctly."""
    if spec.backend == "sqlite":
        if op is Op.READ:
            return {"sql": f"SELECT balance FROM acct WHERE id={spec.resource_key}"}
        return {"sql": f"UPDATE acct SET balance=balance+10 WHERE id={spec.resource_key}"}
    if spec.backend == "http":
        method = "GET" if op is Op.READ else "POST"
        return {"method": method, "url": f"https://api.test/acct/{spec.resource_key}"}
    # file
    return {"path": f"/data/acct/{spec.resource_key}", "mode": "r" if op is Op.READ else "w"}


def build_trace(spec: ScenarioSpec) -> Trace:
    events: list[Event] = []
    for actor in range(spec.n_actors):
        args = dict(_backend_args(spec, Op.WRITE))
        if spec.idempotency_key is not None:
            args["idempotency_key"] = spec.idempotency_key
        # A lock imposes an ordering: serialize non-retry actors via a
        # happens-before edge (each call is causally after the previous one).
        # Unlocked actors are siblings under "turn" (HB-concurrent).
        if spec.locked and spec.pattern != "retry" and actor > 0:
            parent = f"a{actor - 1}"
        else:
            parent = "turn"
        ev = Event(
            id=f"a{actor}",
            tool_name=f"{spec.backend}_write",
            args=args,
            t_start=0.0,
            t_end=10.0,                 # overlapping window for concurrent (unlocked) actors
            agent_id=f"actor-{actor}",
            parent_id=parent,
            idempotency_key=spec.idempotency_key,
        )
        if spec.pattern == "lost_update":
            rid = _resource_id(spec)
            ev.accesses = (ResourceAccess(rid, Op.READ, PROVENANCE_TEST),
                           ResourceAccess(rid, Op.WRITE, PROVENANCE_TEST))
        events.append(ev)
    if spec.pattern == "retry":
        events = events[:2]
        events[1].retry_of = events[0].id
    return Trace(events=events)


@dataclass
class Scenario:
    spec: ScenarioSpec
    tier: str = "curated"

    @property
    def id(self) -> str:
        return self.spec.id

    @property
    def backend(self) -> str:
        return self.spec.backend

    def ground_truth(self) -> GroundTruth:
        return derive_label(self.spec)

    def run(self) -> ScenarioResult:
        trace = build_trace(self.spec)
        resolve_trace(trace)
        races = detect(trace)
        return ScenarioResult(
            scenario_id=self.id, tier=self.tier, backend=self.backend,
            ground_truth=self.ground_truth(), trace=trace, races=races,
        )
