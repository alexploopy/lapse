from __future__ import annotations

from .model import Anomaly, Confidence, DEFAULT_AGENT_ID, Event, Race, ROOT_PARENT_ID, Trace
from .resolve import INFERRED_PROVENANCES

_RULE = "=" * 50
NO_RACES_MSG = "No races detected."

_WHY = {
    Anomaly.WRITE_WRITE: (
        "Why this is a race (no happens-before edge between A and B):\n"
        "  Two concurrent writes to the same resource with no ordering;\n"
        "  the final value depends on which write lands last."
    ),
    Anomaly.LOST_UPDATE: (
        "Why this is a race (no happens-before edge between A and B):\n"
        "  Both read the resource, then write back independently;\n"
        "  one update is lost. No serial order explains the final state."
    ),
    Anomaly.NON_IDEMPOTENT_RETRY: (
        "Why this is a race:\n"
        "  A retried call re-issues a non-idempotent write to the same\n"
        "  resource with no shared idempotency key — the effect happens twice."
    ),
    Anomaly.WRITE_SKEW: (
        "Why this is a race (no happens-before edge between A and B):\n"
        "  Two concurrent transactions each read what the other writes, on\n"
        "  disjoint resources — jointly violating an invariant. The final state\n"
        "  matches no serial order, yet there is no single-resource conflict."
    ),
}

_REMEDY = {
    Anomaly.WRITE_WRITE: (
        "Serialize the two writes (hold a lock / use a DB transaction) or make the\n"
        "  write conditional (compare-and-set) so the second write cannot clobber the first."
    ),
    Anomaly.LOST_UPDATE: (
        "Replace read-then-write with an atomic update (e.g. UPDATE ... SET x = x + n,\n"
        "  or SELECT ... FOR UPDATE) so the two updates cannot interleave."
    ),
    Anomaly.NON_IDEMPOTENT_RETRY: (
        "Attach a shared idempotency key to the original call and its retry so the\n"
        "  server de-duplicates the effect."
    ),
    Anomaly.WRITE_SKEW: (
        "Take a predicate/range lock over both resources, or use SERIALIZABLE\n"
        "  isolation, so the two transactions cannot both commit on stale reads."
    ),
}


def remedy_for(anomaly: Anomaly) -> str:
    return _REMEDY.get(anomaly, "Serialize the conflicting operations.")


_LANGGRAPH_REMEDY = {
    Anomaly.WRITE_WRITE: (
        "In LangGraph: parallel Send/ToolNode branches can't coordinate via shared "
        "state without a reducer — route the writes through a single node, serialize "
        "them, or attach an idempotency key."
    ),
    Anomaly.LOST_UPDATE: (
        "In LangGraph: do the read-modify-write inside one node (single writer) or use "
        "an atomic backend update — parallel branches each read stale state."
    ),
    Anomaly.NON_IDEMPOTENT_RETRY: (
        "In LangGraph: make the tool idempotent or configure ToolNode(handle_tool_errors=...) "
        "so a failed call doesn't re-fire the side effect; pass a stable idempotency key in the args."
    ),
    Anomaly.WRITE_SKEW: (
        "In LangGraph: serialize the dependent writes into one node, or guard them with a "
        "shared lock/transaction — independent branches act on stale reads."
    ),
}


def langgraph_remedy_for(anomaly: Anomaly) -> str:
    return _LANGGRAPH_REMEDY.get(anomaly, "In LangGraph: serialize the conflicting calls into one node.")


def _args(event: Event) -> str:
    return ", ".join(f"{k}={v!r}" for k, v in event.args.items())


def _ops_on(event: Event, resource_id: str) -> str:
    ops = [a.op.value.upper() for a in event.accesses if a.resource_id == resource_id]
    return "/".join(ops) if ops else "?"


def _where(event: Event) -> str:
    return event.spawn_site or event.parent_id or ROOT_PARENT_ID


def _location(event: Event) -> str:
    """Human-readable graph location: node (branch/agent) + turn + id."""
    node = event.branch or (event.agent_id if event.agent_id and event.agent_id != DEFAULT_AGENT_ID else None)
    parts = []
    if node:
        parts.append(f"node={node}")
    if event.turn is not None:
        parts.append(f"turn={event.turn}")
    parts.append(f"id={event.id}")
    return "  ".join(parts)


def _provenance_of(event: Event | None, resource_id: str) -> str | None:
    if event is None:
        return None
    for a in event.accesses:
        if a.resource_id == resource_id:
            return a.provenance
    return None


def render_race(race: Race, trace: Trace) -> str:
    by_id = trace.by_id()
    a = by_id.get(race.event_a_id)
    b = by_id.get(race.event_b_id)
    if a is None or b is None:
        missing = race.event_a_id if a is None else race.event_b_id
        raise KeyError(f"Event '{missing}' referenced by Race is not in trace")
    pa = _provenance_of(a, race.resource_id)
    prov = pa if pa is not None else _provenance_of(b, race.resource_id)
    lines = [
        _RULE,
        f"RACE DETECTED: {race.anomaly.value}",
        f"Resource:  {race.resource_id}",
        f"Resolved by:  {prov or 'unknown'}",
        *( ["  (resource id INFERRED from tool name/args — add @reads/@writes to be sure)"]
           if prov in INFERRED_PROVENANCES else [] ),
        f"Severity:  {race.severity.value}",
        f"Confidence: {race.confidence.value}",
        *( ["  (POTENTIAL: these calls did not overlap in the observed run, but have "
            "no ordering guarantee — a retry, async, or parallel executor could "
            "interleave them.)"]
           if race.confidence is Confidence.POTENTIAL else [] ),
        "",
        "Conflicting tool calls:",
        f"  [A] {_ops_on(a, race.resource_id)} {a.tool_name}({_args(a)})  {_location(a)}",
        f"  [B] {_ops_on(b, race.resource_id)} {b.tool_name}({_args(b)})  {_location(b)}",
        "",
        _WHY.get(race.anomaly, ""),
        "",
        f"Suggested fix:\n  {remedy_for(race.anomaly)}\n  {langgraph_remedy_for(race.anomaly)}",
        "",
        (f"Minimal repro: run [A] {a.tool_name}(...) and [B] {b.tool_name}(...) "
         f"concurrently on {race.resource_id}; the interleaving above reproduces it."),
        _RULE,
    ]
    return "\n".join(lines)


def render_minimal(mr) -> str:
    if mr is None:
        return "Nothing to minimize (no provoked race)."
    names = "  ↔  ".join(f"{e.tool_name}({_args(e)})" for e in mr.witness_events)
    return (
        f"Minimized:  conflict group {mr.group_before} → {mr.group_after} calls   |   "
        f"interleaving {mr.steps_before} → {mr.steps_after} steps  (1-minimal)\n"
        f"Witness:    {names}   on {mr.resource}\n"
        f"Essence:    {mr.essence}"
    )


def render_report(races: list[Race], trace: Trace) -> str:
    from lapse.diagnostics import declared_template_warnings, resolution_warnings

    if not trace.events:
        return "No tool calls were captured (nothing to analyze)."
    body = NO_RACES_MSG if not races else "\n\n".join(render_race(r, trace) for r in races)
    warns = resolution_warnings(trace) + declared_template_warnings(trace)
    if warns:
        body += "\n\n" + "Resolution warnings:\n" + "\n".join(f"  - {w}" for w in warns)
    return body
