from __future__ import annotations

from collections import defaultdict

from lapse.decorators import footprints_for
from lapse.model import Trace
from lapse.resolve import INFERRED_PROVENANCES, missing_template_keys


def resolution_warnings(trace: Trace) -> list:
    """Warn when same-tool, same-turn calls resolve (by heuristic) to different ids.

    That divergence usually means the heuristic failed to identify the shared
    resource — a likely missed collision the user should pin with @reads/@writes.

    A single event that legitimately accesses multiple distinct resources (e.g. a
    transfer with from_account and to_account) is NOT warned about; the warning
    only fires when at least two *distinct events* in the same (tool, turn) group
    resolve to different inferred ids.
    """
    groups: dict = defaultdict(set)
    group_events: dict = defaultdict(set)
    for e in trace.events:
        if e.turn is None:
            continue
        for a in e.accesses:
            if a.provenance in INFERRED_PROVENANCES:
                key = (e.tool_name, e.turn)
                groups[key].add(a.resource_id)
                group_events[key].add(e.id)
    warnings: list = []
    for (tool, _turn), ids in sorted(groups.items(), key=lambda kv: kv[0][0]):
        if len(ids) >= 2 and len(group_events[(tool, _turn)]) >= 2:
            warnings.append(
                f"Tool {tool!r} resolved to {len(ids)} different inferred resource ids "
                f"in one turn ({', '.join(sorted(ids))}). If these are the same resource, "
                f"add @reads/@writes so the race is not missed."
            )
    return warnings


def declared_template_warnings(trace: Trace) -> list:
    """Warn when a declared @reads/@writes template has a key absent from a tool's
    args (it resolves to a '?' placeholder, collapsing distinct resources)."""
    warnings: list = []
    seen: set = set()
    for e in trace.events:
        for _op, template in footprints_for(e.tool_name):
            missing = missing_template_keys(template, e.args)
            if not missing:
                continue
            key = (e.tool_name, template, tuple(sorted(missing)))
            if key in seen:
                continue
            seen.add(key)
            warnings.append(
                f"Tool {e.tool_name!r} declares {template!r} but arg(s) "
                f"{', '.join(sorted(missing))} are missing — the resource id "
                f"collapses to a '?' placeholder, so distinct resources may collide. "
                f"Check the template keys match the tool's argument names."
            )
    return warnings
