from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class Op(str, Enum):
    READ = "read"
    WRITE = "write"


class Anomaly(str, Enum):
    WRITE_WRITE = "write-write"
    LOST_UPDATE = "lost update"
    NON_IDEMPOTENT_RETRY = "non-idempotent retry"
    WRITE_SKEW = "write skew"


class Confidence(str, Enum):
    OBSERVED = "OBSERVED"
    POTENTIAL = "POTENTIAL"
    PROVOKED = "PROVOKED"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


# Load-bearing identity strings shared across capture, resolve, report, and provoke.
# happens-before grouping relies on these matching byte-for-byte at every site.
ROOT_PARENT_ID = "root"
DEFAULT_AGENT_ID = "main"

# Closed provenance vocabulary for ResourceAccess.provenance. These strings are
# persisted in trace JSON — do NOT rename the values. resolve.INFERRED_PROVENANCES
# is built from the two inferred tags.
PROVENANCE_DECLARED = "declared"   # from @reads/@writes footprints
PROVENANCE_HEURISTIC = "heuristic" # name-hint classification
PROVENANCE_DEFAULT = "default"     # conservative fallback (unknown tool)
PROVENANCE_TEST = "test"           # synthetic test/eval fixtures
PROVENANCE_HTTP = "http"           # HTTP adapter
PROVENANCE_SQL = "sql"             # SQL adapter
PROVENANCE_FILE = "file"           # filesystem adapter


@dataclass(frozen=True)
class ResourceAccess:
    resource_id: str
    op: Op
    provenance: str  # one of the PROVENANCE_* constants below
    commutative: bool = False


@dataclass
class Event:
    id: str
    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    result: Any = None
    error: Optional[str] = None
    t_start: float = 0.0
    t_end: float = 0.0
    agent_id: str = DEFAULT_AGENT_ID
    parent_id: Optional[str] = None
    spawn_site: Optional[str] = None
    retry_of: Optional[str] = None
    idempotency_key: Optional[str] = None
    turn: Optional[int] = None
    branch: Optional[str] = None
    accesses: tuple[ResourceAccess, ...] = ()


@dataclass
class Trace:
    events: list[Event] = field(default_factory=list)

    def by_id(self) -> dict[str, Event]:
        return {e.id: e for e in self.events}


@dataclass
class Race:
    anomaly: Anomaly
    resource_id: str
    event_a_id: str
    event_b_id: str
    confidence: Confidence = Confidence.OBSERVED
    severity: Severity = Severity.HIGH

    def to_dict(self) -> dict[str, Any]:
        return {
            "anomaly": self.anomaly.value,
            "resource_id": self.resource_id,
            "event_a_id": self.event_a_id,
            "event_b_id": self.event_b_id,
            "confidence": self.confidence.value,
            "severity": self.severity.value,
        }


def _event_to_dict(e: Event) -> dict[str, Any]:
    return {
        "id": e.id,
        "tool_name": e.tool_name,
        "args": e.args,
        "result": e.result,
        "error": e.error,
        "t_start": e.t_start,
        "t_end": e.t_end,
        "agent_id": e.agent_id,
        "parent_id": e.parent_id,
        "spawn_site": e.spawn_site,
        "retry_of": e.retry_of,
        "idempotency_key": e.idempotency_key,
        "turn": e.turn,
        "branch": e.branch,
        "accesses": [
            {"resource_id": a.resource_id, "op": a.op.value, "provenance": a.provenance,
             "commutative": a.commutative}
            for a in e.accesses
        ],
    }


def _event_from_dict(d: dict[str, Any]) -> Event:
    return Event(
        id=d["id"],
        tool_name=d["tool_name"],
        args=d.get("args", {}),
        result=d.get("result"),
        error=d.get("error"),
        t_start=d.get("t_start", 0.0),
        t_end=d.get("t_end", 0.0),
        agent_id=d.get("agent_id", DEFAULT_AGENT_ID),
        parent_id=d.get("parent_id"),
        spawn_site=d.get("spawn_site"),
        retry_of=d.get("retry_of"),
        idempotency_key=d.get("idempotency_key"),
        turn=d.get("turn"),
        branch=d.get("branch"),
        accesses=tuple(
            ResourceAccess(
                resource_id=a["resource_id"],
                op=Op(a["op"]),
                provenance=a.get("provenance", PROVENANCE_DEFAULT),
                commutative=a.get("commutative", False),
            )
            for a in d.get("accesses", [])
        ),
    )


def trace_to_json(trace: Trace) -> str:
    """Serialize a Trace to JSON. Note: ``default=str`` means non-JSON-serializable ``result``/arg values are stringified — lossy, not type-round-trip-safe."""
    return json.dumps({"events": [_event_to_dict(e) for e in trace.events]}, indent=2, default=str)


def trace_from_json(s: str) -> Trace:
    data = json.loads(s)
    return Trace(events=[_event_from_dict(d) for d in data["events"]])
