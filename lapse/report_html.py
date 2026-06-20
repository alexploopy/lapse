from __future__ import annotations

from html import escape

from lapse.model import DEFAULT_AGENT_ID, Race, Trace
from lapse.report import NO_RACES_MSG

_STYLE = """
body{font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:2rem;color:#111;background:#fafafa}
h1{font-size:18px} h2{font-size:14px;color:#444;margin:1.5rem 0 .4rem}
.race{border:1px solid #e0c0c0;border-radius:8px;background:#fff;padding:1rem 1.25rem;margin:1rem 0;
      box-shadow:0 1px 3px rgba(0,0,0,.06)}
.badge{display:inline-block;background:#c0392b;color:#fff;border-radius:4px;padding:2px 8px;font-weight:600}
.res{font-family:ui-monospace,monospace;background:#f3f3f3;padding:1px 6px;border-radius:4px}
.call{font-family:ui-monospace,monospace;margin:.25rem 0;padding:.4rem .6rem;background:#f7f7f9;border-left:3px solid #c0392b}
.meta{color:#666;font-size:12px}
svg{background:#fff;border:1px solid #e3e3e3;border-radius:8px}
text{font:11px ui-monospace,monospace;fill:#222}
.lanelbl{fill:#666}
""".strip()

_BAR_W = 120
_BAR_H = 22
_GAP_X = 16
_GAP_Y = 14
_PAD = 40


def _ops_on(event, resource_id):
    ops = [a.op.value.upper() for a in event.accesses if a.resource_id == resource_id]
    return "/".join(ops) if ops else "?"


def _args(event):
    return ", ".join(f"{k}={v!r}" for k, v in event.args.items())


def _raced_ids(races: list) -> set:
    ids: set = set()
    for r in races:
        ids.add(r.event_a_id)
        ids.add(r.event_b_id)
    return ids


def _column_of(events) -> dict:
    """Map each event id to a column index by turn (same turn -> same column);
    turn-less events get trailing columns in arrival order."""
    if all(e.turn is None for e in events):
        return {e.id: i for i, e in enumerate(events)}
    distinct = sorted({e.turn for e in events if e.turn is not None})
    col = {t: i for i, t in enumerate(distinct)}
    out: dict = {}
    nxt = len(distinct)
    for e in events:
        if e.turn is None:
            out[e.id] = nxt
            nxt += 1
        else:
            out[e.id] = col[e.turn]
    return out


def _node_of(event) -> str | None:
    return event.branch or (event.agent_id if event.agent_id and event.agent_id != DEFAULT_AGENT_ID else None)


def _swimlane_svg(trace: Trace, races: list) -> str:
    events = trace.events
    if not events:
        return '<svg width="200" height="40"><text x="10" y="24">(no events)</text></svg>'
    raced = _raced_ids(races)
    col = _column_of(events)
    row = {e.id: i for i, e in enumerate(events)}          # one lane per event
    ncols = max(col.values()) + 1
    width = _PAD + ncols * (_BAR_W + _GAP_X) + _PAD
    height = _PAD + len(events) * (_BAR_H + _GAP_Y) + _PAD

    def xy(eid):
        return _PAD + col[eid] * (_BAR_W + _GAP_X), _PAD + row[eid] * (_BAR_H + _GAP_Y)

    parts = [f'<svg class="swimlane" width="{width}" height="{height}" '
             f'role="img" aria-label="swimlane timeline">']
    # race connectors first (under the bars): same-column events align vertically
    for r in races:
        if r.event_a_id in row and r.event_b_id in row:
            x1, y1 = xy(r.event_a_id)
            x2, y2 = xy(r.event_b_id)
            parts.append(f'<line x1="{x1 + _BAR_W // 2}" y1="{y1 + _BAR_H}" '
                         f'x2="{x2 + _BAR_W // 2}" y2="{y2}" stroke="#c0392b" '
                         f'stroke-width="2" stroke-dasharray="3 2"/>')
    for e in events:
        x, y = xy(e.id)
        fill = "#f9d6d2" if e.id in raced else "#eef1f5"
        stroke = "#c0392b" if e.id in raced else "#c7ccd3"
        node = _node_of(e)
        short = escape((e.tool_name + (f" [{node}]" if node else ""))[:22])
        provs = sorted({a.provenance for a in e.accesses if a.provenance})
        prov_str = ("  provenance=" + ",".join(provs)) if provs else ""
        full = escape(f"{e.tool_name}({_args(e)})" + (f"  node={node}" if node else "")
                      + (f"  turn={e.turn}" if e.turn is not None else "")
                      + prov_str)
        parts.append(f'<rect x="{x}" y="{y}" width="{_BAR_W}" height="{_BAR_H}" rx="4" '
                     f'fill="{fill}" stroke="{stroke}"><title>{full}</title></rect>')
        parts.append(f'<text x="{x + 6}" y="{y + 15}">{short}</text>')
    parts.append('</svg>')
    return "".join(parts)


def _conflict_svg(races: list, trace: Trace) -> str:
    if not races:
        return ""
    ids = sorted(_raced_ids(races))
    by_id = trace.by_id()
    node_w = 150
    pos = {eid: (_PAD + i * (node_w + 70), _PAD + 70) for i, eid in enumerate(ids)}
    width = _PAD + len(ids) * (node_w + 70) + _PAD
    height = 180
    parts = [f'<svg class="conflict" width="{width}" height="{height}" '
             f'role="img" aria-label="conflict graph">']
    for r in races:
        if r.event_a_id in pos and r.event_b_id in pos:
            x1, y1 = pos[r.event_a_id]
            x2, y2 = pos[r.event_b_id]
            mx = (x1 + x2) / 2 + node_w / 2
            parts.append(f'<line x1="{x1 + node_w}" y1="{y1 + _BAR_H // 2}" '
                         f'x2="{x2}" y2="{y2 + _BAR_H // 2}" stroke="#c0392b" stroke-width="2"/>')
            parts.append(f'<text x="{mx}" y="{y1 - 8}" fill="#c0392b" text-anchor="middle">'
                         f'{escape(r.anomaly.value)}</text>')
    for eid in ids:
        x, y = pos[eid]
        e = by_id.get(eid)
        node = _node_of(e) if e is not None else None
        label = escape(((e.tool_name if e is not None else eid) + (f" [{node}]" if node else ""))[:24])
        parts.append(f'<rect x="{x}" y="{y}" width="{node_w}" height="{_BAR_H}" rx="4" '
                     f'fill="#f9d6d2" stroke="#c0392b"><title>{escape(eid)}</title></rect>')
        parts.append(f'<text x="{x + 6}" y="{y + 15}">{label}</text>')
    parts.append('</svg>')
    return "".join(parts)


def _card(race, by_id, extra: str = "") -> str:
    a = by_id.get(race.event_a_id)
    b = by_id.get(race.event_b_id)

    def call(ev):
        if ev is None:
            return '<div class="call">(event not in trace)</div>'
        return (f'<div class="call">[{escape(_ops_on(ev, race.resource_id))}] '
                f'{escape(ev.tool_name)}({escape(_args(ev))})</div>')

    return (
        '<div class="race">'
        f'<span class="badge">{escape(race.anomaly.value)}</span> '
        f'on <span class="res">{escape(race.resource_id)}</span>'
        f'<div class="meta">severity {escape(race.severity.value)} · '
        f'confidence {escape(race.confidence.value)}</div>'
        f'{call(a)}{call(b)}'
        f'{extra}'
        '</div>'
    )


def _provenance_note(race, by_id) -> str:
    a = by_id.get(race.event_a_id)
    b = by_id.get(race.event_b_id)
    prov = None
    for ev in (a, b):
        if ev is None:
            continue
        for acc in ev.accesses:
            if acc.resource_id == race.resource_id:
                prov = acc.provenance
                break
        if prov:
            break
    if prov is None:
        return ""
    note = f' · resolved by {escape(prov)}'
    from lapse.resolve import INFERRED_PROVENANCES
    if prov in INFERRED_PROVENANCES:
        note += ' (inferred — add @reads/@writes)'
    return note


def render_html(races: list, trace: Trace) -> str:
    from lapse.diagnostics import resolution_warnings

    by_id = trace.by_id()
    if races:
        cards = "".join(_card(r, by_id, extra=f'<div class="meta">{_provenance_note(r, by_id)}</div>')
                        for r in races)
    else:
        cards = f"<p>{NO_RACES_MSG}</p>"
    conflict = _conflict_svg(races, trace)
    conflict_section = (f'<h2>Conflict graph</h2>{conflict}' if conflict else '')
    warns = resolution_warnings(trace)
    warns_section = ""
    if warns:
        items = "".join(f"<li>{escape(w)}</li>" for w in warns)
        warns_section = f'<h2>Resolution warnings</h2><ul>{items}</ul>'
    return (
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<title>Lapse race report</title>"
        f"<style>{_STYLE}</style></head><body>"
        f"<h1>Lapse — {len(races)} race(s) detected</h1>"
        f"<h2>Swimlane timeline</h2>{_swimlane_svg(trace, races)}"
        f"{conflict_section}"
        f"<h2>Findings</h2>{cards}"
        f"{warns_section}"
        "</body></html>\n"
    )
