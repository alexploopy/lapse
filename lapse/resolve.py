from __future__ import annotations

import re

from .adapters import file_access, http_access, sql_access
from .decorators import commutative_for, footprints_for
from .model import (
    Event,
    Op,
    PROVENANCE_DECLARED,
    PROVENANCE_DEFAULT,
    PROVENANCE_HEURISTIC,
    ResourceAccess,
    Trace,
)

_READ_HINTS = ("get", "list", "read", "fetch", "search", "find", "lookup", "query", "view")
_WRITE_HINTS = (
    "create", "update", "delete", "charge", "post", "set", "write", "send",
    "add", "remove", "insert", "pay", "book", "cancel", "refund", "issue",
)
_IDEMPOTENCY_KEYS = ("idempotency_key", "idempotencyKey", "Idempotency-Key", "client_token", "request_id")
_ID_KEYS = (
    # domain identifiers first (most specific)
    "from_account", "to_account", "account_id", "account",
    "customer_id", "user_id", "order_id", "sku",
    "recipient", "target", "entity_id", "object_id",
    "resource_id", "path", "url",
    # payment/entity identifiers — used only when no higher-level customer/account
    # id is present, so a double-charge still collides on customer_id above.
    "payment_intent", "payment_intent_id", "charge_id", "payment_id",
    "invoice_id", "subscription_id",
    # generic identifiers last
    "id", "key",
)
INFERRED_PROVENANCES = frozenset({PROVENANCE_HEURISTIC, PROVENANCE_DEFAULT})

_TEMPLATE_RE = re.compile(r"\{([^}]+)\}")

TOOL_URI_SCHEME = "tool://"


def tool_resource_uri(tool_name: str, ident: object | None = None) -> str:
    """Heuristic resource id for a tool call. ``ident=None`` collapses to the bare
    ``tool://<name>`` (coarser → over-reports conflicts, the safe direction)."""
    if ident is None:
        return f"{TOOL_URI_SCHEME}{tool_name}"
    return f"{TOOL_URI_SCHEME}{tool_name}/{ident}"


def _fill(template: str, args: dict) -> str:
    return _TEMPLATE_RE.sub(lambda m: str(args.get(m.group(1), "?")), template)


def missing_template_keys(template: str, args: dict) -> list[str]:
    """Template keys (e.g. ``{id}``) that have no matching argument — these fill
    with a ``?`` placeholder and silently collapse distinct resources together."""
    return [m.group(1) for m in _TEMPLATE_RE.finditer(template) if m.group(1) not in args]


def extract_idempotency_key(args: dict) -> str | None:
    for k in _IDEMPOTENCY_KEYS:
        if args.get(k) is not None:
            return str(args[k])
    return None


def _classify(name: str) -> tuple[Op, str]:
    lname = name.lower()
    for h in _READ_HINTS:
        if lname.startswith(h) or f"_{h}" in lname:
            return Op.READ, PROVENANCE_HEURISTIC
    for h in _WRITE_HINTS:
        if lname.startswith(h) or f"_{h}" in lname:
            return Op.WRITE, PROVENANCE_HEURISTIC
    return Op.WRITE, PROVENANCE_DEFAULT  # conservative: unknown tools may write


def _heuristic_resource_id(event: Event) -> str:
    """Pick the single most-specific identifier arg as the resource id.

    Over-collapse to a bare ``tool://<name>`` when no identifier arg is present —
    coarser ids over-report conflicts (the safe direction for a bug-finder) and
    never produce an unpredictable arg-blob that fails to collide reliably.
    """
    relevant = {k: v for k, v in event.args.items() if k not in _IDEMPOTENCY_KEYS}
    for k in _ID_KEYS:
        if relevant.get(k) is not None:
            return tool_resource_uri(event.tool_name, relevant[k])
    return tool_resource_uri(event.tool_name)


def _heuristic_accesses(event: Event, op: Op, provenance: str) -> tuple[ResourceAccess, ...]:
    """One access per distinct identifier argument.

    A multi-entity tool (e.g. ``transfer(from_account, to_account)``) touches more
    than one resource; emitting only the first id hides a collision on the others.
    A generic ``id``/``key`` is dropped once a domain id matched (it names the same
    entity). Falls back to a bare ``tool://<name>`` when no identifier arg exists.
    """
    relevant = {k: v for k, v in event.args.items() if k not in _IDEMPOTENCY_KEYS}
    ids: list = []
    seen: set = set()
    for k in _ID_KEYS:
        if k in ("id", "key") and ids:
            continue  # a generic id is redundant once a domain id matched
        v = relevant.get(k)
        if v is not None and str(v) not in seen:
            ids.append(v)
            seen.add(str(v))
    if not ids:
        return (ResourceAccess(tool_resource_uri(event.tool_name), op, provenance),)
    return tuple(
        ResourceAccess(tool_resource_uri(event.tool_name, v), op, provenance) for v in ids
    )


def resolve(event: Event) -> tuple[ResourceAccess, ...]:
    fps = footprints_for(event.tool_name)
    if fps:
        base = tuple(
            ResourceAccess(_fill(template, event.args), Op(op), PROVENANCE_DECLARED)
            for op, template in fps
        )
    else:
        base = None
        for adapter in (http_access, sql_access, file_access):
            acc = adapter(event)
            if acc is not None:
                base = acc
                break
        if base is None:
            op, provenance = _classify(event.tool_name)
            base = _heuristic_accesses(event, op, provenance)
    comm_ids = {_fill(t, event.args) for t in commutative_for(event.tool_name)}
    if not comm_ids:
        return base
    return tuple(
        ResourceAccess(a.resource_id, a.op, a.provenance, commutative=True)
        if a.resource_id in comm_ids else a
        for a in base
    )


def resolve_trace(trace: Trace) -> None:
    for e in trace.events:
        if not e.accesses:
            e.accesses = resolve(e)
        if e.idempotency_key is None:
            e.idempotency_key = extract_idempotency_key(e.args)
